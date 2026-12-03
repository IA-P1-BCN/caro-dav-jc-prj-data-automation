# Flujo de trabajo

Acordado en las issues #1–#10. Lo que esté marcado *(pendiente)* no está decidido.

- `main` es la rama de integración y entrega. **Nunca se hace push directo.**
- Cada issue tiene una rama corta, en inglés y en minúsculas: `type/<issue>-<descripcion>`, por
  ejemplo `feat/3-docker-compose-mysql-import`.
- Los commits siguen Conventional Commits: `type(scope): description`.
- Cada PR va a `main` y necesita la aprobación de **otra** persona. El merge se autoriza aparte.
- Hacer commit, push, PR, merge, crear releases o comentar en GitHub requiere autorización explícita
  de la persona responsable.
- **Cerrar la issue con la PR:** si la PR completa la issue, su descripción lleva `Closes #N`. Al
  hacer merge, GitHub cierra la issue y el Project la pasa a *Done*. `Refs #N` (o «Avanza #N»)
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
  *(provisional hasta T02)*.
