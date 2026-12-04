# Bitácora del proyecto

Documento coordinado por David Lafuente (@davidlafuentem), con asistencia de OpenCode. Cada
integrante registra sus contribuciones; preservar autorías, fuentes y resultados comprobados.
No es prueba por sí sola de comprensión independiente o funcionamiento en producción.

## 2026-12-02 · T02: base compartida y acuerdo con T11

- Objetivo: entorno reproducible y comandos comunes, sin interferir con el EDA de David en T11,
  la infraestructura de Juan Carlos o el dashboard de Carolay.
- Base observada `64f1ebd`; rama `chore/2-shared-project-foundation`, worktree independiente.
- Decisión: Python 3.12, EDA con Matplotlib/PNG para revisión en GitHub. Separar ejecución a
  resultados ignorados de incorporación explícita al notebook versionado.
- Reutilización: pandas toma su pin del dashboard por constraints; runtime EDA no instala
  Streamlit/Plotly. Locks derivados para EDA/dev; no reestructurar archivos de Carolay.
- Implementación: bootstrap, runner, Task, pytest/Ruff, OpenSpec y CI local. No ETL o EDA de T11.
- Error y aprendizaje: copiar un intérprete standalone macOS a venv rompió carga de libpython;
  bootstrap ajustado a symlinks POSIX, sin borrar entornos ajenos. Pruebas detectaron timeout
  ineficaz con canales síncronos: corregido con kernel manager asíncrono y limpieza explícita.
- Resultado final local: 103 tests Python correctos (17 nuevos comunes), siete escenarios y
  tres controles T01, pip check/Ruff correctos y dos cambios OpenSpec válidos. Perfil EDA mínimo
  verificado sin Streamlit/Plotly; notebook sintético con entradas reales verificadas produjo
  PNG y metadatos sin cambiar el fuente. No se afirma CI remota, Windows o EDA T11 comprobados.
- Automatización: auditoría incompleta, falta revisión y credencial/workflow; propuesta en
  `project-automation.md`, sin mutaciones remotas. CI local no sustituye ese ciclo.
- Próximos pasos: revisión/publicación autorizadas, activación de automatización pendiente y
  reproducción final de T11 con el entorno común; evidencia detallada en verificación T02.

Esta es una entrada contemporánea, no reconstrucción de todas las sesiones anteriores. Evidencia
de T01 y T03 se conserva en sus documentos; no se inventan fechas/aprobaciones retrospectivas.

## 2026-12-03 · T02: revisión manual y publicación autorizada

- Solicitud: conservar instrucciones manuales en documentación y PR, y preparar commit/push/PR.
- Decisión de costes: tras comprobar que el repo es público y los runners estándar son gratuitos,
  se aceptó mantener Linux/Windows y desactivar cachés de Actions. No se modifican presupuestos
  ni políticas de la organización; la publicación no autoriza merge o automatización del Project.
- Herramienta: `task python:manual` genera fixtures positivas/de error en una carpeta nueva
  ignorada para inspeccionar PNG, fuente y metadatos. No depende del notebook real de T11.
- Verificación y resultados de publicación/CI: se comunicarán sobre la revisión observada;
  manual y alcance en `docs/verification/T02.md`. No se da por hecho que la revisión humana pasó.
- Antes de publicar: 103 tests y controles de lint/OpenSpec correctos; dos ejecuciones manuales
  aisladas conservadas, éxito/error y PNG comprobados estructuralmente. La revisión visual sigue
  pendiente. Se identifica solapamiento documental con T04/#15 para preservar ambas entregas.

## 2026-12-03 · T02: texto ausente detectado por el usuario

- Revisión manual descubrió stdout ausente en una copia; no bastaba verificar PNG. Se conserva
  aquella salida y se amplían las pruebas sin inventar el texto faltante ni retocar artefactos.
- Un retraso simulado de IOPub reprodujo publicación parcial con advertencia en el runner
  anterior. Se cambia a fallo obligatorio y espera explícita; no se afirma que la traza histórica
  permita atribuir con certeza ese mecanismo a la primera copia.
- Fixture explicada para personas: 3 es suma ficticia; gráfico de (1,3)/(2,4), no datos Olist.
- Nueva regresión exige texto por celda, stdout/stderr/última celda y fallo de recepción de
  salidas. Se repiten controles locales y CI al publicar un nuevo commit en la misma PR #16.
- Resultado local: 105 tests, lint y OpenSpec correctos; la regresión de canal retrasado falla
  antes del arreglo y pasa después. La nueva copia manual conserva 3, explicación y PNG;
  detalle y limitación de revisión visual en `docs/verification/T02.md`.

## 2026-12-03 · T02/T11: coordinación tras integrar T04

- Solicitud: conservar README mínimo y actualizar ambas ramas con main tras PR #15.
  Base remota observada: `827f9d486d55d807dd80cc938888fc385d33cafa`.
- Se incorpora main por separado, sin mezclar commits entre T02 y T11. En ambas ramas
  el único conflicto de contenido era README: T04 quitó las secciones donde T02/T11
  añadían entradas. Se conserva diagrama/inicio rápido, enlaces útiles y atribución,
  sin restaurar «Cambios por PR». AGENTS/workflow heredan el acuerdo de describir cada PR.
- Se aclara en el workflow T02 que cerrar una issue no demuestra por sí solo el cambio
  de su tarjeta a Done; depende de automatización verificada. No se modifica el Project.
- T02: 105 tests correctos, siete escenarios T01 y tres controles adicionales correctos;
  lint correcto, dos cambios OpenSpec válidos y Task reconoce comandos SQL/Python juntos.
- T11: 24 pruebas y Ruff correctos; ejecución `20261203T135453Z-740541bc` sobre originales
  verificados y ejecutor actualizado T02. Técnica/numérica correctas y mismos agregados
  que la ejecución guardada anterior; cinco PNG, sin IDs individuales/rutas personales
  en salidas textuales. Evidencias y procedimiento en `docs/verification/T11.md` de T11.
  Registro coordinado de este hito, no reconstrucción de toda la historia de T11.
- No se arrancó Docker, no se comprobó SQL contra MySQL ni se promocionó el notebook.
  Revisión humana y combinación final de T02/T11 integradas siguen pendientes.
- Ambas incorporaciones quedan localmente preparadas sin commit/push; publicar las
  correcciones y finalizar los commits requiere autorización. No hay merge remoto.

## 2026-12-03 · T02: actualización del estado documental

- Actualización posterior al hito anterior: las incorporaciones autorizadas se publicaron como
  T02 `7204a7a` y T11 `5c438f3`, sin merge remoto a main. Los pendientes de commit/push de
  aquella entrada describen su momento de redacción, no el estado actual de esas incorporaciones.
- PR #16 sin conflictos con main `827f9d4`. CI run `47121303820` correcta en Linux, Windows
  y OpenSpec sobre `7204a7a`. Juan Carlos aprobó esa misma revisión el 2026-12-03;
  no se infieren pruebas manuales concretas de su comentario breve.
- Revisión local repetida: 105 tests, ejemplos T01, Ruff y dos cambios OpenSpec correctos.
- Se actualizan manual, tareas y auditoría; la descripción de la PR se pone al día con la
  cabecera publicada, distinguiendo esta nueva documentación local aún sin publicar.
- Project #68 ya tiene `In Review` y la issue #2 está en él. No se conoce el mecanismo de
  esa transición; readiness incompleto y ninguna activación realizada desde esta sesión.
- Continúan pendientes el acuerdo físico de generaciones o aplazamiento aceptado, pruebas
  manuales registradas y merge autorizado con verificación de main. No se da por cerrada T02.

## 2026-12-03 · T02: acuerdo físico autorizado y publicación documental

- El usuario aprueba la propuesta de selector en fichero y autoriza generar documentación,
  commit y push a PR #16. No se autoriza merge ni se implementan entregables T06/T07/T08.
- Fuente única: sección de publicación/lectura en `docs/development.md`. Selector JSON bajo
  `output/`, generaciones inmutables y lectura de un único conjunto; fallos no deben activar
  un conjunto parcial. Se explicitan exclusión de escritores y pruebas operativas pendientes.
- Se incorpora la actualización documental anterior de estado, CI, aprobación y Project.
  El acuerdo del usuario no se atribuye a los compañeros ni a una implementación funcional.
- Comprobación documental realizada: dos cambios OpenSpec válidos en modo estricto y diff
  sin errores. CI/revisión de la nueva cabecera se comunicarán tras observarlas, sin reutilizar
  como propias las de `7204a7a`.
- Pendientes: revisión del consumidor, desarrollo y pruebas del protocolo en sus issues,
  registro de revisión manual T02 e integración autorizada separadamente.

## 2026-12-03 · T06: núcleo local de validación/publicación

- David Lafuente (@davidlafuentem), con asistencia de OpenCode, inicia núcleo independiente
  en `feat/6-validated-csv-publication`, base main `f87d054`. T05 #18 sigue en borrador sin
  revisión/merge; no se copian su extracción ni commits y no se modifica el dashboard.
- Esquemas/tipos leídos desde T01; comprobaciones exactas, evidencia de origen explícita,
  generaciones separadas, exclusión previa al productor, manifiesto y selector final. Revisión
  inicial detectó que comparar literalmente reglas numéricas con explicación podía omitirlas;
  se corrigió y añadió una regresión que verifica el error concreto antes de conciliación.
- Pruebas ficticias: primer pase común 122 correctas; suite T06 ampliada 21 correctas con
  Python 3.12.11. Ruff específico correcto. Contenedor Linux UID 10001: primer pase 17 correcto;
  prueba adicional con escritor rw y lector ro confirma lectura consistente y EROFS 30 al
  intentar escribir. Volumen propio retirado. Evidencia y pasos en `docs/verification/T06.md`.
- Propuesta implementada de bloqueo abandonado: fallar sin eliminarlo automáticamente;
  recuperación real y metadatos necesitan revisión del equipo. No se afirma durabilidad ante
  corte eléctrico ni compatibilidad Windows verificada. Sin salida real activada.
- Pendientes: T05 integrada, conciliación independiente de la misma instantánea MySQL,
  entrada/empaquetado, lector T07/T08, procesos/interrupción y almacenamiento de destino.
  Automatización Project incompleta; sin cambios de tarjeta o configuración. Sin CP/PR de T06.
- Pase final: 126 tests comunes correctos, 21 T06 correctos también en Linux UID 10001, lint
  común y específico correctos. Instalación del lock npm existente comunica aviso crítico
  OpenSpec/cross-spawn (`GHSA-ghv9-86vm-4v8m`, Windows batch); se confirma con audit y se deriva
  a coordinación T02, sin actualización forzada ni afirmar explotación local.

## 2026-12-03 · T06: integración MySQL, contenedor y publicación Olist

- David Lafuente (@davidlafuentem), con asistencia de OpenCode. El usuario solicita avanzar
  T06 funcional con MySQL; T05 #18 continúa pendiente de revisión/merge. Se mantiene la
  separación de ramas y se introduce un callback mínimo en T05 para leer evidencia dentro
  de su transacción; no se copia extracción o SQL a T06 ni se modifica el dashboard/Compose.
- T06 reutiliza checks T04, concilia datos nativos y calcula huellas de siete tablas de origen
  en la misma instantánea; entrada operacional y contenedor con contexto T05 explícito,
  credenciales solo por entorno y UID 10001. La imagen usa T05 local más el ajuste identificado
  por hash, no una dependencia declarada ya integrada. Huellas de código en el manifiesto;
  revisión Git dentro del contenedor desconocida, sin inventarla.
- MySQL ficticio run `086293fbf1d64882ae898caa7af438c5`: publicación 3/4/3 correcta, sumas
  42.00/3.00/33.00 BRL y recursos retirados. Commit concurrente verificado sin contaminar snapshot;
  errores de conciliación, negativos y huérfanos bloquean sin perder la salida previa.
  Se distinguen denegación de privilegios 1142 y transacción readonly 1792.
- Primeros intentos Olist fallaron antes de importar: el arnés pasaba MYSQL_HOST al servidor,
  interfiriendo con el cliente de inicialización. Mecanismo reproducido, entorno separado,
  diagnóstico de startup conservado antes de limpiar y regresión añadida, sin modificar scripts T03.
- Run Olist `2917828422724ca08c61300765d58c9b`: correcto en MySQL 8.4.13 y contenedor T06,
  96.478 pedidos / 110.197 artículos / 100.756 pagos; productos 13.221.498,11 BRL, flete
  2.198.275,64 BRL y pagos 15.422.461,77 BRL, coincidentes con T01. Dos generaciones con CSV
  idénticos y primera conservada; nueve originales intactos, contenedores/red retirados.
- Pruebas iniciales ampliadas: 136 comunes correctas, 31 T06 correctas en Linux; tras regresión
  de entorno, 32 T06 correctas por Task. T05 131 correctas, lint correcto. Procedimiento,
  fallos, hashes, advertencias y límites en `docs/verification/T06.md`.
- Pendientes: verificación final de diff, revisión/CI de cambios nuevos, integración de T05,
  Compose/lector y Windows/almacenamiento de destino. Sin nuevo CP, PR, merge o cambios de tarjetas.

## 2026-12-04 · T06: cierre de verificación local del avance MySQL

- Pase final: 137 tests comunes correctos, 32 T06 también correctos en contenedor Linux;
  Ruff y tres cambios OpenSpec estrictos correctos. T05: 26 tests en contenedor correctos.
- Repetición ficticia por Task con entorno separado para servidor y cliente:
  `b110816500494ad68b9bff05a9e20d4c`, correcta y recursos temporales retirados. La ejecución
  Olist identificada en el hito anterior conserva su evidencia exacta de código e imagen.
- El avance permanece local en sus dos ramas; no se ha repetido CP ni se atribuye CI anterior
  a los nuevos cambios. Integración de T05, revisión y entorno compartido continúan pendientes.

## 2026-12-04 · T05/T06: autorización de publicación separada

- El usuario autoriza CP de ambos avances y revisión de Caro (@carovasq), y confirma
  expresamente pasar PR #18 de borrador a lista para revisión. T06 se entrega parcial,
  con dependencia T05 visible y sin cerrar #6. No se autoriza ni realiza merge.
- Se comprobarán CI de cada cabecera publicada y solicitud de revisión de forma separada;
  los resultados locales anteriores no se convierten en evidencia remota por el push.

## 2026-12-04 · T06: fallo de fixture detectado en Windows

- CP publicado: T05 `2036153` en PR #18 lista para revisión, T06 `140700f` en PR #20 parcial;
  Caro solicitada en ambas, sin merge. T05 run `47319485786` completo correcto.
- T06 run `47319739060`: Linux/OpenSpec correctos, Windows 136 correctas y una prueba fallida.
  El test de versión usaba lectura/escritura con codificación predeterminada: en CP1252 la
  sustitución de texto UTF-8 no ocurría y los bytes finales quedaban intactos. El parser de
  producción aceptaba correctamente la versión 1 que la fixture no había cambiado.
- Se reproduce ese mecanismo sin depender de la locale del host y se corrige únicamente
  la fixture: UTF-8 explícito y verificación previa de mutación real antes de esperar rechazo.
  Sin cambios de parser/validación/consultas o datos reales. Pendiente comprobar la corrección
  local y CI remota de su revisión exacta; no se da por superado Windows todavía.
- Corrección local verificada: 138 tests comunes, 33 T06 dentro de contenedor Linux, lint
  y OpenSpec correctos. Se publica como seguimiento de la misma entrega autorizada y se
  espera la CI nueva; la producción y las fuentes de la prueba Olist no cambian.
