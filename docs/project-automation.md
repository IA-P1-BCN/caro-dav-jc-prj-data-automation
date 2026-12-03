# Automatización de tarjetas · Auditoría T02

David Lafuente (@davidlafuentem), con asistencia de OpenCode. Auditoría de solo lectura realizada
el 2026-12-02; no configura credenciales, reglas ni estados. Verificar de nuevo antes de activar.

## Estado observado

- Repositorio `IA-P1-BCN/caro-dav-jc-prj-data-automation`, organización, integración/default `main`.
- Project de organización **#68**, tarjetas de issues comprobadas separadamente de asignación.
- Campo Status: `Todo`, `In Progress`, `Done`. **Falta revisión**.
- No se observaron workflows publicados ni secretos de Actions por nombre. El readiness del kit
  falla por falta de `.github/personal-github.json` en main. No implica que el acceso local de gh
  sea una credencial válida para Actions; son permisos independientes.
- Issue #2 ya aparecía `In Progress`; no se cambió su tarjeta en esta sesión.
- CI local preparada no es automatización del Project ni prueba de checks obligatorios.
- Preview del instalador existente ejecutado sin `--apply`, para este repo, integración main y
  Project #68; identifica los cuatro archivos necesarios y no los instala. `ci.yml` se revisó:
  solo checks sin mutaciones de tarjetas, por tanto no es un consumidor competidor de estados.
  El preview propone `In Review`, pero no crea esa opción ni valida una credencial real.

## Propuesta de activación, pendiente de autorización

1. Añadir una opción `In Review` al campo Status del Project #68; conservar los IDs/opciones
   existentes. Afecta al tablero compartido; no hacerlo desde una prueba de código.
2. Preparar con el kit existente una única automatización para integración **main** y nombres
   exactos `In Progress` / `In Review` / `Done`; inspeccionar que no haya consumidores competidores.
3. Configurar una credencial de mínimos privilegios para ese Project/repositorio, mediante UI
   segura o stdin; nunca en chat, argumentos, código o logs. No extraer secretos existentes.
4. Publicar los archivos mediante PR revisada; el listener privilegiado ejecutará solo código
   confiable de la rama default, nunca el código de una PR con el token del Project.
5. Tras autorización adicional, activar y probar inicio, PR lista, solicitud de cambios y merge
   revisado; observar tarjetas reales. No probar con issues ajenas ni cerrar una tarea incompleta.

La propuesta incluye cambios remotos, notificaciones e historial que podrían persistir. Las
ejecuciones pueden consumir minutos de Actions. Requiere autorización explícita y una prueba
acordada; instalar archivos localmente no concede permisos ni demuestra funcionamiento.

Flujo deseado: inicio → In Progress; PR no borrador lista → In Review; cambios solicitados →
In Progress; merge revisado/autorizado → issue cerrada y Done. Un push no borra una revisión
bloqueante. No confundir issue, PR, tarjeta, aprobación, merge y cierre. No hay merge automático.

## Mientras esté pendiente

Informar el bloqueo y acordar una excepción manual temporal si se necesita; no omitirlo ni
afirmar automatización activa. T02 entrega auditoría/propuesta; activación, secretos y cambios
de campo no están autorizados por iniciar la implementación. No se aplicaron en esta entrega.
