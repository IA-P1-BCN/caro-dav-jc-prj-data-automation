# Automatización de tarjetas · Auditoría T02

David Lafuente (@davidlafuentem), con asistencia de OpenCode. Auditoría de solo lectura realizada
el 2026-12-02 y actualizada el 2026-12-03 y 2026-12-07; no configura credenciales, reglas ni estados.
Verificar de nuevo antes de activar.

## Estado comprobado para T10 · 2026-12-07

- Se confirma el Project de la organización IA-P1-BCN, número 68, y sus opciones Status:
  `Todo`, `In Progress`, `In Review` y `Done`. Los IDs no se copian de otro proyecto ni se
  configuran desde esta auditoría. La issue #2 ya está **cerrada/Done**; el dato abierto de
  la sección histórica no es el estado actual.
- #10 se observó abierta y su tarjeta en `Todo` durante la preparación T10. No se mueve por
  crear la rama, hacer push o ejecutar pruebas; no se ha acordado/ejecutado una excepción manual
  ni se ha probado una transición automática de esa tarjeta.
- Main incorpora #23 en `a743a54`; CI [47814662255](https://github.com/IA-P1-BCN/caro-dav-jc-prj-data-automation/actions/runs/47814662255)
  completa y correcta para ese SHA. El repositorio ya tiene `.github/workflows/ci.yml` en main:
  el 404 histórico de diciembre 3 ya no describe la CI actual. CI de pruebas no es automatización
  de tarjetas; sus permisos `contents: read` no habilitan cambios en Projects.
- Sigue sin haber una configuración `.github/personal-github.json` versionada en main, y el
  readiness del kit continúa incompleto. La lista visible de nombres de secretos de repositorio
  está vacía; no se leen valores, y eso no demuestra ausencia de credenciales de organización
  o automatizaciones nativas no inspeccionadas.
- No se ha verificado el ciclo completo inicio → revisión → cambios → cierre/Done. Ver una
  tarjeta Done o una PR aprobada no permite atribuir la transición a una regla concreta.
  La propuesta de activación que sigue permanece pendiente de autorización, no aplicada.

## Observación histórica · 2026-12-03

- Project de organización #68: Status tiene `Todo`, `In Progress`, `Done` e **`In Review`**.
  La issue #2 está abierta y su tarjeta está en `In Review`. No se cambió desde esta sesión;
  no se ha determinado qué persona o regla produjo esa transición.
- PR #16: cabecera `7204a7a2f2e2925ccc3528876687e163f1e74445`, sin conflictos con main
  `827f9d486d55d807dd80cc938888fc385d33cafa`. CI Linux/Windows/OpenSpec correcta y aprobación
  publicada de Juan Carlos (@jcxk) para esa cabecera. Esto no es un merge ni activa tarjetas.
- La consulta de `.github/workflows` en main devuelve 404. La CI existe y se ejecuta en la PR;
  no se debe confundir con un workflow del Project instalado en main.
- `gh secret list --json name` devuelve una lista vacía de secretos de repositorio visibles.
  No demuestra ausencia de credenciales de organización u otros mecanismos no inspeccionados.
- El readiness sigue incompleto: no se pudo leer `.github/personal-github.json` en main.
  No se han verificado las transiciones automáticas de inicio, revisión, cambios y finalización.

## Observación histórica · 2026-12-02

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

1. Reutilizar la opción **ya existente** `In Review` del Project #68 y verificar sus IDs/opciones
   antes de configurar. No volver a crearla ni cambiar el tablero desde una prueba de código.
2. Preparar con el kit existente una única automatización para integración **main** y nombres
   exactos `In Progress` / `In Review` / `Done`; inspeccionar que no haya consumidores competidores.
3. Configurar una credencial de mínimos privilegios para ese Project/repositorio, mediante UI
   segura o stdin, solo si tras revisar los accesos disponibles hace falta; nunca en chat,
   argumentos, código o logs. No extraer secretos existentes.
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
