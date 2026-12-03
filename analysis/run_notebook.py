"""T11 numerical/provenance adapter for the common notebook executor owned by T02.

David Lafuente (@davidlafuentem), assisted by OpenCode. Does not install packages,
execute its own kernel, download data, publish or overwrite the source notebook.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import subprocess
from pathlib import Path

try:
    import nbformat
    import eda
except ModuleNotFoundError as error:
    raise SystemExit(f"Falta {error.name}; preparar el entorno EDA Python 3.12 acordado con T02.") from None

ROOT = eda.ROOT
NOTEBOOK = ROOT / "analysis" / "olist_eda.ipynb"


def notebook_source_hash(path: Path) -> str:
    notebook = nbformat.read(path, as_version=4)
    # Saved outputs do not define the executable source cells.
    source = [(cell.cell_type, cell.source) for cell in notebook.cells]
    return hashlib.sha256(json.dumps(source, ensure_ascii=False).encode()).hexdigest()


def load_common(foundation: Path):
    path = foundation / "tools" / "eda_runner.py"
    if not path.is_file():
        raise ValueError("Falta el ejecutor común de T02. Integrar T02 o indicar su copia local con --foundation-dir")
    spec = importlib.util.spec_from_file_location("t02_eda_runner", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def numerical_checks(notebook) -> dict:
    results = [output.get("data", {}).get("application/json")
               for cell in notebook.cells for output in cell.get("outputs", [])]
    checks = next((value for value in reversed(results) if isinstance(value, dict)
                   and value.get("source_tables_checked") == len(eda.FILES)), None)
    if checks is None or checks.get("status") != "passed":
        raise ValueError("La ejecución técnica terminó, pero no consta conciliación numérica T11 correcta")
    return checks


def relevant_sources() -> dict[str, str]:
    paths = [*sorted((ROOT / "analysis").glob("*.py")),
             ROOT / "dashboard/config.py", ROOT / "dashboard/metrics.py",
             ROOT / "docs/verification/t01_values.py",
             ROOT / "docs/verification/profile_t01_source.py",
             ROOT / "docs/evidence/olist-profile.json"]
    return {path.relative_to(ROOT).as_posix(): eda.sha256(path) for path in paths}


def promote(run_dir: Path) -> int:
    """Explicit local promotion of reviewed aggregates/images, with a backup.

    This does not constitute a human analytical approval or a publication.
    Normal execution never calls this function.
    """
    run_dir = run_dir.resolve()
    if not run_dir.is_relative_to((ROOT / "analysis/results").resolve()):
        raise ValueError("La promoción solo acepta resultados locales de analysis/results")
    evidence = json.loads((run_dir / "t11.json").read_text())
    if evidence["technical_status"] != "succeeded" or evidence["numerical_status"] != "passed":
        raise ValueError("No se promueve una ejecución técnica o numéricamente fallida")
    if evidence["source_cells_sha256"] != notebook_source_hash(NOTEBOOK):
        raise ValueError("Las celdas fuente han cambiado; repetir ejecución antes de promover")
    if evidence.get("relevant_files_sha256") != relevant_sources():
        raise ValueError("El código relevante cambió; no usar resultados obsoletos")
    contract = ROOT / evidence["contract"]["path"]
    if eda.sha256(contract) != evidence["contract"]["sha256"]:
        raise ValueError("El contrato cambió; repetir ejecución")
    executed_path = run_dir / "olist_eda.executed.ipynb"
    if eda.sha256(executed_path) != evidence["executed_notebook_sha256"]:
        raise ValueError("La copia ejecutada cambió después de la verificación")
    if eda.sha256(run_dir / "checks.json") != evidence["checks_sha256"]:
        raise ValueError("La evidencia numérica cambió después de la verificación")
    executed = nbformat.read(executed_path, as_version=4)
    numerical_checks(executed)
    if notebook_source_hash(run_dir / "olist_eda.executed.ipynb") != evidence["source_cells_sha256"]:
        raise ValueError("Las celdas de la copia ejecutada no corresponden a esta ejecución")
    current = nbformat.read(NOTEBOOK, as_version=4)
    backup = run_dir / "source.before-promotion.ipynb"
    if backup.exists():
        raise ValueError("Esta ejecución ya tiene copia previa; no se sobrescribe")
    backup.write_bytes(NOTEBOOK.read_bytes())
    for original, result in zip(current.cells, executed.cells, strict=True):
        if original.cell_type == "code":
            original.outputs = result.outputs
            original.execution_count = result.execution_count
    current.metadata["t11_execution"] = evidence
    nbformat.write(current, NOTEBOOK)
    print("Resultados incorporados al notebook local; copia previa conservada. "
          "Revisión humana pendiente; sin publicación.")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=eda.data_directory())
    parser.add_argument("--foundation-dir", type=Path, default=ROOT,
                        help="Only until T02 is integrated: its read-only local worktree")
    parser.add_argument("--promote-run", type=Path,
                        help="Explicitly replace saved outputs, not source cells; keeps a backup")
    args = parser.parse_args(argv)
    if args.promote_run:
        return promote(args.promote_run)
    foundation = args.foundation_dir.resolve()
    common = load_common(foundation)
    # External T02 code is also identified; it must not be silently mixed with
    # the T11 revision while the two branches have not yet been integrated.
    dependencies = {
        name: eda.sha256(foundation / name)
        for name in ["tools/eda_runner.py", "requirements/eda.in", "requirements/eda.lock"]
    }
    foundation_revision = subprocess.check_output(
        ["git", "-C", str(foundation), "rev-parse", "HEAD"], text=True).strip()
    foundation_dirty = bool(subprocess.check_output(
        ["git", "-C", str(foundation), "status", "--porcelain"], text=True).strip())
    source_before = eda.sha256(NOTEBOOK)
    cells_before = notebook_source_hash(NOTEBOOK)
    relevant_before = relevant_sources()
    # One executor only. T02 verifies data and contract, uses a fresh kernel
    # with this worktree's interpreter, strips secret env values and records
    # the actual dirty working-tree identity. It owns installation and Task.
    run_dir = common.run_notebook(ROOT, NOTEBOOK, args.data_dir, ROOT / "analysis" / "results")
    execution_path = run_dir / "olist_eda.executed.ipynb"
    executed = nbformat.read(execution_path, as_version=4)
    record = json.loads((run_dir / "run.json").read_text())
    numerical_status = "not_passed"
    try:
        checks = numerical_checks(executed)
        if eda.sha256(NOTEBOOK) != source_before:
            raise ValueError("El notebook fuente cambió durante la ejecución; no se promueven resultados")
        if relevant_sources() != relevant_before:
            raise ValueError("El código relevante cambió durante la ejecución")
        for name, digest in dependencies.items():
            if eda.sha256(foundation / name) != digest:
                raise ValueError("T02 cambió durante la ejecución; repetir sobre revisiones estables")
        numerical_status = "passed"
        (run_dir / "checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2) + "\n")
        evidence = {
            "run_id": record["run_id"], "started_utc": record["started_utc"],
            "code": record["code"], "source_cells_sha256": cells_before,
            "notebook_source_file_sha256": source_before,
            "relevant_files_sha256": relevant_before,
            "contract": record["contract"], "inputs": record["inputs"],
            "environment": record["environment"],
            "foundation": {"revision": foundation_revision, "dirty": foundation_dirty,
                           "files_sha256": dependencies, "same_worktree": foundation == ROOT},
            "technical_status": record["status"], "numerical_status": numerical_status,
            "analytical_review": "pending_human_review",
            "integrated_T02_verification": "pending" if foundation != ROOT else "performed_locally",
        }
        executed.metadata["t11_execution"] = evidence
        nbformat.write(executed, execution_path)
        evidence["executed_notebook_sha256"] = eda.sha256(execution_path)
        evidence["checks_sha256"] = eda.sha256(run_dir / "checks.json")
        (run_dir / "t11.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n")
    finally:
        (run_dir / "numerical-status.json").write_text(json.dumps({
            "technical_status": record["status"], "numerical_status": numerical_status,
            "analytical_review": "pending_human_review"}, indent=2) + "\n")
    print(f"Técnica: {record['status']}; conciliación: {numerical_status}; revisión humana: pendiente.\n"
          f"Resultados: {run_dir.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, RuntimeError, FileNotFoundError) as error:
        raise SystemExit(f"No se puede completar T11: {error}") from None
