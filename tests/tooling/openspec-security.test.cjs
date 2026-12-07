// David Lafuente (@davidlafuentem), assisted by OpenCode.
// Only known synthetic code in disposable directories; no credentials or real data.
const assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const { createRequire } = require('node:module');
const os = require('node:os');
const path = require('node:path');
const { test } = require('node:test');

const root = path.resolve(__dirname, '../..');
const config = require('../../package.json');
const lock = require('../../package-lock.json');
const openspecRoot = path.join(root, 'node_modules/@fission-ai/openspec');
const fromOpenSpec = createRequire(path.join(openspecRoot, 'package.json'));
const crossSpawn = fromOpenSpec('cross-spawn');
const installedSpawn = fromOpenSpec('cross-spawn/package.json');

function assertReviewedSpawnVersion(version) {
  const release = /^7\.(0|[1-9]\d*)\.(0|[1-9]\d*)$/.exec(version);
  assert.ok(release, 'cross-spawn must be a stable release in the reviewed major 7');
  const minor = Number(release[1]);
  const patch = Number(release[2]);
  assert.ok(minor > 1 || (minor === 1 && patch >= 2), 'cross-spawn must be >= 7.1.2');
}

test('version guard rejects releases below 7.1.2 and unreviewed major or prerelease versions', () => {
  for (const version of ['7.0.6', '7.1.0', '7.1.1', '8.0.0', '7.1.2-rc.1', 'invalid']) {
    assert.throws(() => assertReviewedSpawnVersion(version), assert.AssertionError, version);
  }
  for (const version of ['7.1.2', '7.1.10', '7.2.0', '7.10.0']) {
    assertReviewedSpawnVersion(version);
  }
});

test('reviewed override is installed and every locked cross-spawn is patched', () => {
  const expected = config.overrides['@fission-ai/openspec']['cross-spawn'];
  assert.equal(installedSpawn.version, expected);
  assertReviewedSpawnVersion(expected);
  assert.equal(require(path.join(openspecRoot, 'package.json')).version,
    config.devDependencies['@fission-ai/openspec']);
  const entries = Object.entries(lock.packages).filter(([name]) => name.endsWith('/cross-spawn'));
  assert.ok(entries.length > 0);
  for (const [, entry] of entries) {
    assert.equal(entry.version, expected);
    assert.ok(entry.integrity);
  }
});

function temporary(t) {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), 't02 synthetic arguments '));
  t.after(() => fs.rmSync(directory, { recursive: true, force: true }));
  return directory;
}

const argumentsFixture = ['spaces and á', '" & echo T02_UNEXPECTED_COMMAND & "', '%T02_ARGUMENT%', '!T02_ARGUMENT!'];

function checkArguments(command, args, cwd) {
  const result = crossSpawn.sync(command, args, {
    cwd, encoding: 'utf8', timeout: 15000,
    env: { ...process.env, T02_ARGUMENT: 'must-not-expand', 'T02_ARGUMENT^': 'must-not-expand-either' },
  });
  assert.ifError(result.error);
  assert.equal(result.status, 0, result.stderr);
  assert.deepEqual(JSON.parse(result.stdout), argumentsFixture);
}

test('native executable preserves synthetic arguments literally', (t) => {
  const cwd = temporary(t);
  const script = path.join(cwd, 'echo arguments.cjs');
  fs.writeFileSync(script, 'console.log(JSON.stringify(process.argv.slice(2)));\n');
  checkArguments(process.execPath, [script, ...argumentsFixture], cwd);
});

test('Windows batch outside node_modules forwards arguments without command or variable expansion',
  { skip: process.platform !== 'win32' }, (t) => {
    const cwd = temporary(t);
    const script = path.join(cwd, 'echo arguments.cjs');
    const batch = path.join(cwd, 'forward fixture.cmd');
    fs.writeFileSync(script, 'console.log(JSON.stringify(process.argv.slice(2)));\n');
    fs.writeFileSync(batch, `@"${process.execPath}" "${script}" %*\r\n`);
    // Verify the fixture works before exercising the potentially ambiguous arguments.
    const preflight = crossSpawn.sync(batch, ['preflight'], { cwd, encoding: 'utf8', timeout: 15000 });
    assert.ifError(preflight.error);
    assert.equal(preflight.status, 0, preflight.stderr);
    assert.deepEqual(JSON.parse(preflight.stdout), ['preflight']);
    checkArguments(batch, argumentsFixture, cwd);
  });

test('OpenSpec CLI accepts a valid isolated change and rejects a malformed one', (t) => {
  const cwd = temporary(t);
  const spec = path.join(cwd, 'openspec/changes/fixture/specs/fixture/spec.md');
  fs.mkdirSync(path.dirname(spec), { recursive: true });
  fs.writeFileSync(path.join(cwd, 'openspec/changes/fixture/proposal.md'),
    '# Synthetic fixture\n\n## Why\nTest validation.\n\n## What Changes\n- A test.\n\n## Impact\nNone.\n');
  fs.writeFileSync(spec, '# Fixture\n\n## ADDED Requirements\n\n### Requirement: Preserve values\n' +
    'The fixture SHALL preserve values.\n\n#### Scenario: Validate\n- **WHEN** checked\n- **THEN** values remain\n');
  const validate = () => spawnSync(process.execPath,
    [path.join(openspecRoot, 'bin/openspec.js'), 'validate', '--all', '--strict', '--no-interactive'],
    { cwd, encoding: 'utf8', timeout: 30000, env: { ...process.env, OPENSPEC_TELEMETRY: '0' } });
  const good = validate();
  assert.ifError(good.error);
  assert.equal(good.status, 0, good.stdout + good.stderr);
  fs.writeFileSync(spec, '# Malformed: no requirements or scenarios\n');
  const bad = validate();
  assert.ifError(bad.error);
  assert.equal(bad.status, 1, bad.stdout + bad.stderr);
});
