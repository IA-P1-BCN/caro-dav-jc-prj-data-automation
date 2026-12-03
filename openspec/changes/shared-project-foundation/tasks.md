## 1. Preparación y aislamiento
- [x] 1.1 Inspeccionar issue, instrucciones, ramas, estado de main y límites de T11.
- [x] 1.2 Reutilizar worktree limpio de T02 sin tocar notebook o entorno de T11.
- [x] 1.3 Auditar campos, workflows y nombres de secretos de Project, sin extraer credenciales.

## 2. Entorno y ejecución
- [x] 2.1 Definir dependencias por perfil, locks y bootstrap Python 3.12 local.
- [x] 2.2 Preparar runner con hashes, kernel nuevo, PNG y trazabilidad sin sobrescribir fuente.
- [x] 2.3 Añadir pruebas aisladas de éxito, error, timeout, entradas y conservación.
- [x] 2.4 Añadir Task, configuración pytest/Ruff y preparación local de CI/OpenSpec fijados.
- [x] 2.5 Completar documentación y repetir todas las comprobaciones pertinentes.
- [x] 2.6 Registrar el diseño de publicación/lectura autorizado por el usuario: `actual.json`
  selecciona `generaciones/<id>/`; fuente única en `docs/development.md`. Implementación
  y pruebas en T06/T07/T08, sin atribuirles aceptación o ejecución todavía no emitidas.

## 3. Revisión y activación
- [x] 3.1 Publicación autorizada: PR #16, cabecera observada `7204a7a`.
- [x] 3.2 Observar CI real correcta: run `47121303820`, Linux/Windows/OpenSpec sobre `7204a7a`.
- [x] 3.3 Registrar aprobación de Juan Carlos (@jcxk) sobre `7204a7a`; no equivale a merge
  ni garantiza que una cabecera posterior conserve esa aprobación.
- [ ] 3.4 Registrar comprobaciones manuales del revisor; la aprobación breve no detalla esas pruebas.
- [ ] 3.4a Revisión del acuerdo físico por el consumidor T07/T08 antes de su integración;
  metadatos y mecanismo de exclusión deben concretarse en sus entregas.
- [ ] 3.5 Merge autorizado y comprobación integrada de main.

## 4. Activación adicional, fuera de la autorización actual
- [ ] 4.1 Obtener autorización específica para credencial/workflows del Project y verificar
  transiciones reales. `In Review` ya existe; T02 exige auditoría/propuesta, no su activación
  implícita. Esta casilla no demuestra por sí sola incumplimiento del alcance de la issue.

David Lafuente (@davidlafuentem), con asistencia de OpenCode.
