# AGENTS.md

Guía para agentes y personas que trabajen en este repo. Es corta a propósito: cada tema tiene su
fichero. Lee solo lo que necesites. Este fichero pertenece a T02 (#2), que puede ampliarlo.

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

## Reglas que no se saltan
- Nunca hagas push directo a `main`. Cada PR necesita la aprobación de otra persona.
- Nada de secretos en Git: `.env` no se sube, y `.env.example` lleva solo valores ficticios.
- Los CSV originales no van en Git: `task data:fetch` los descarga de la release verificada.
- Grano: no unas artículos con pagos (ni con reseñas) sin agregar antes.
- Toda PR explica en su descripción qué aporta y cómo probarlo. El `README.md` es mínimo: solo
  cambia si cambia el recorrido o el inicio rápido.
- Una PR que completa su issue lleva `Closes #N` en la descripción. `Refs #N` no la cierra.
- No publiques nada (releases, comentarios, merges) sin autorización de la persona responsable.

## Comandos
`task --list` muestra todos. `task demo` hace el recorrido completo, y `task lint` y `task test`
lanzan las comprobaciones.
