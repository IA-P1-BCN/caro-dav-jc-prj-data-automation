# Flujo de trabajo

Acordado en las issues #1–#10 y ampliación T11 (#14). Lo marcado *(pendiente)* no está verificado.

- `main` es la rama de integración y entrega. **Nunca se hace push directo.**
- Cada issue tiene una rama corta, en inglés y en minúsculas: `type/<issue>-<descripcion>`, por
  ejemplo `feat/3-docker-compose-mysql-import`.
- Los commits siguen Conventional Commits: `type(scope): description`.
- Cada PR va a `main` y necesita la aprobación de **otra** persona. El merge se autoriza aparte.
- Hacer commit, push, PR, merge, crear releases o comentar en GitHub requiere autorización explícita
  de la persona responsable.
- **Cerrar la issue con la PR:** si la PR completa la issue, su descripción lleva `Closes #N`. Al
  hacer merge en la rama predeterminada, GitHub cierra la issue. El paso del Project a *Done*
  depende de su automatización configurada y verificada; no se presupone. `Refs #N` (o «Avanza #N»)
  enlaza pero **no cierra**: úsalo solo en entregas parciales y cierra la issue a mano cuando
  termine.
- Propietarios:
  - Compose, MySQL, importación y dataset: Juan Carlos (T03/T04).
  - Contenedor ETL y CSV: David (T05/T06).
  - Dashboard: Carolay (T07/T08).
  - Especificación (T01) y estructura común (T02): David, con revisión de los tres.
- No se tocan ficheros de otra persona sin coordinarlo con ella.
- **Cada PR** explica en su descripción qué aporta y cómo probarlo. El `README.md` se mantiene
  mínimo y solo se toca si cambia el recorrido o el inicio rápido. Si cambia un acuerdo, se
  actualiza también el fichero de `docs/agents/` que corresponda.
- Las evidencias de verificación van en `docs/verification/<tarea>.md`. Esta ubicación es
  ratificada en T02; la bitácora común es `docs/project-log.md`.
- T11 controla `analysis/` y `docs/verification/T11.md`. T02 controla herramientas comunes,
  versiones, AGENTS.md y CI. Cada sesión usa su worktree y `.venv`; README y bitácora se editan
  coordinadamente. No crear otra definición de datos/KPIs fuera de la especificación T01.
- Pruebas nuevas del tooling común: `tests/python/` (Python) y `tests/tooling/` (Node/OpenSpec).
  Se conservan las pruebas existentes de
  `dashboard/tests/`, T01 en `docs/verification/` y Bats en `tests/scripts/`, sin mover trabajo de
  otros integrantes. `pyproject.toml` define la colección Python autorizada; comandos en
  [development.md](../development.md).
- Propuesta/estado de automatización de tarjetas: [project-automation.md](../project-automation.md).

Actualización T02: David Lafuente (@davidlafuentem), con asistencia de OpenCode. Conserva el
flujo y contribuciones originales de Juan Carlos; no representa aprobación técnica automática.

## Preparación T05
`etl/` pertenece a T05; comandos aislados en `etl/Taskfile.yml` y verificación en
`docs/verification/T05.md`. No se copia tooling de T02 ni SQL de T04. El montaje de consultas
en Compose se coordina con Juan Carlos antes de modificarlo. El usuario comunica el acuerdo
para añadirlo el 2026-12-03 y se incorpora en T05. Publicación de CSV pertenece a
T06. T02 y T04 ya están en main; sus herramientas y consultas se reutilizan. Las unitarias
ETL están en el recorrido común; CI Docker preparada aún sin publicación/verificación remota.
La integración se prueba con Compose aislado y Olist real; la revisión final con Juan Carlos
sigue pendiente. Credenciales del servidor temporal no equivalen a configuración permanente.

Actualización T05: David Lafuente (@davidlafuentem), con asistencia de OpenCode; conserva los
acuerdos y contribuciones originales del equipo.
