# AGENTS.md

Guía para agentes y personas que trabajen en este repo. Es corta a propósito: cada tema tiene su
fichero. Lee solo lo que necesites. Base compartida de T02 (#2).

## Fuente autorizada
- **Datos e indicadores:** [especificación OpenSpec](openspec/changes/define-initial-data-contract/specs/olist-data/spec.md)
  (T01). Columnas, claves, KPIs, filtros y reglas de calidad se definen **solo** ahí. No los
  copies; enlázalos.
- **Enunciado:** [Factoria-F5-madrid/IA-project-data-automation](https://github.com/Factoria-F5-madrid/IA-project-data-automation).

## Según la tarea
| Vas a… | Lee |
|---|---|
| crear una rama, un commit o una PR, o tocar ficheros de otra persona | [docs/agents/workflow.md](docs/agents/workflow.md) |
| tocar Docker, MySQL, el dataset, la importación o `scripts/` | [docs/agents/data-and-infra.md](docs/agents/data-and-infra.md) |
| escribir consultas, la ETL o el dashboard | la especificación de arriba, [queries/README.md](queries/README.md) y [docs/data-provenance.md](docs/data-provenance.md) |
| verificar o dejar evidencias | `docs/verification/<tarea>.md` |
| instalar Python, ejecutar notebooks, pruebas o CI | [docs/development.md](docs/development.md) |
| preparar o verificar extracción ETL | [etl/README.md](etl/README.md) y [docs/verification/T05.md](docs/verification/T05.md) |
| verificar el recorrido integrado en Mac o preparar permisos/cuenta lectora | [docs/verification/T10.md](docs/verification/T10.md) y [docs/setup-docker.md](docs/setup-docker.md) |
| automatizar tarjetas del Project | [docs/project-automation.md](docs/project-automation.md) |

## Reglas que no se saltan
- Nunca hagas push directo a `main`. Cada PR necesita la aprobación de otra persona.
- Nada de secretos en Git: `.env` no se sube, y `.env.example` lleva solo valores ficticios.
- Los CSV originales no van en Git: `task data:fetch` los descarga de la release verificada.
- Grano: no unas artículos con pagos (ni con reseñas) sin agregar antes.
- Toda PR explica en su descripción qué aporta y cómo probarlo. El `README.md` es mínimo: solo
  cambia si cambia el recorrido o el inicio rápido.
- Una PR que completa su issue lleva `Closes #N` en la descripción. `Refs #N` no la cierra.
- No publiques nada (releases, comentarios, merges) sin autorización de la persona responsable.
- Python común: 3.12; `.venv` exclusivo por worktree. No paquetes globales, kernels registrados
  globalmente ni entornos mutables compartidos. Las versiones proceden de `requirements/*.in`
  y sus locks derivados; el pin existente de pandas se reutiliza sin cambiar el dashboard.
- T11 controla `analysis/` y `docs/verification/T11.md`; T02 controla herramientas comunes,
  dependencias, CI y esta guía. Coordinar README y bitácora; no modificar el notebook desde T02.
- Bitácora autorizada: [docs/project-log.md](docs/project-log.md). Una entrada por hito con
  resultados reales, limitaciones y decisiones; no registrar secretos o conversaciones excluidas.
- Un notebook técnicamente ejecutado no demuestra que sus cifras sean correctas. Revisar
  conciliaciones y salidas agregadas antes de incorporarlas al notebook versionado.

## Comandos
`task --list` muestra todos. `task demo` cubre infraestructura, importación, publicación y dashboard;
no el EDA. Antes exige reemplazar las tres contraseñas de ejemplo. La preparación root de salida
solo admite una raíz vacía: nunca cambiar permisos recursivos o borrar bloqueos como reparación.
`task lint` / `task test`: infraestructura existente. `task python:lint` / `task python:test`:
tooling, T01, fixtures del dashboard y pruebas unitarias ETL sin MySQL. Los comandos Docker
de T05 son explícitos y separados (`task --dir etl --list`). `task eda:setup` prepara EDA (descarga paquetes);
`task eda:run` verifica datos locales y escribe solo una copia ignorada. `task spec:check`
valida OpenSpec tras `npm ci --ignore-scripts`. CI y automatización no se declaran activas hasta
observar su ejecución real; un AGENTS.md no impone protecciones de GitHub por sí mismo.

Actualización T02: David Lafuente (@davidlafuentem), con asistencia de OpenCode. Conserva la guía
original de Juan Carlos y las fuentes del equipo.
