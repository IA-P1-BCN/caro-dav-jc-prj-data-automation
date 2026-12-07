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

## 2026-12-03 · T02: reparación local de dependencia vulnerable

- David Lafuente (@davidlafuentem), con asistencia de OpenCode. Mantenimiento autorizado
  separado de T06 en `fix/2-openspec-security-dependencies`, base main `f87d054`. T02 #2
  cerrada/Done; no se reabre ni modifica su tarjeta. T06 publicada en `1f7145c`, sin PR.
- Aviso oficial confirmado: `GHSA-ghv9-86vm-4v8m`, ejecución de comandos mediante argumentos
  batch Windows en cross-spawn vulnerable. No hay evidencia de explotación en el proyecto.
- Se probó OpenSpec 2.3.0: valida, pero introduce tres entradas altas por skills/tar y cambia
  requisito Node. Se descartó esa migración. Solución acotada: OpenSpec conservado y override
  de cross-spawn 7.1.2; lock cambia solo esa distribución. Sin `audit fix --force`.
- Resultado macOS Node 26.11.1: instalación desde lock y audit con cero avisos conocidos,
  tres regresiones correctas, batch Windows omitido explícitamente, dos cambios OpenSpec
  válidos. CI ampliada localmente para probar OpenSpec/argumentos y audit en Linux/Windows.
- Procedimiento y límites en `docs/verification/T02.md#reparacion-seguridad-openspec`.
  El usuario autoriza CP y PR con revisión de Caro (@carovasq), sin merge. Pendiente observar
  Windows/Node 24 remoto y revisión humana; sin cambios
  de Python/ETL/dashboard/datos. Automatización Project incompleta, sin activación.

## 2026-12-03 · T05: actualización desde las últimas PR integradas

- Solicitud: continuar T05 desde main actualizado, sin perder la preparación local existente.
- Base incorporada por avance directo: `f87d054b22adb32e12e988712d162c39793e0425`, con
  T04/#15, T02/#16 y T11/#17 mergeadas. No se hace merge remoto ni commit/push T05.
- Copia de seguridad local conservada; 19 archivos no versionados restaurados inicialmente
  byte a byte. Se resuelven solapamientos de README/workflow conservando main y aportaciones
  T05. Los textos de preparación se actualizan para no seguir tratando T02/T04 como abiertas.
- Verificación: 18 pruebas T05 correctas con Python 3.12.11; no se arranca Docker o MySQL.
- Pendientes: adaptar dependencias y CI comunes, acordar montaje SQL y repetir integración
  final con servicios ficticios aislados. Procedimiento/resultados en `docs/verification/T05.md`.

## 2026-12-03 · T05: cierre técnico local y coordinación final

- Objetivo autorizado: completar el máximo de T05 sin editar Compose de Juan Carlos o
  implementar publicación T06, y concretar lo necesario para terminar la entrega.
- Dependencias: se conserva la versión/hashes del conector solo en `etl/requirements.lock`
  dentro de Docker. Entorno dev exclusivo preparado desde T02 con pip check correcto;
  se confirma ausencia de conector en host y pruebas sin dependencia de MySQL compartido.
- Pruebas ETL incluidas en pytest común y lint; dos regresiones nuevas (driver ausente y
  consulta sin tabla). Resultado: **125 pruebas correctas**, 20 ETL dentro de Docker correctas,
  Ruff correcto y tres cambios OpenSpec válidos. Build con hashes/pip check y smoke correctos.
- Integración local real con MySQL 8.4.13 ficticio, run
  `d89115882d58469a8e19f09d89cce18b`: consultas exactas T04, snapshot, tipos, fallos y
  selección vacía correctos; 3 pedidos / 4 artículos / 3 pagos. Fuentes identificadas por
  hashes antes/después, base `f87d054` y dirty. Todos los recursos temporales retirados,
  contenedores previos conservados; no se usa Olist o una base de otro integrante.
- CI ampliada localmente con job Docker Linux, sin secretos/artefactos/publicación de imagen;
  YAML/acciones por SHA comprobados. No se afirma que la CI remota T05 haya ejecutado.
- Compose intacto y validado en lectura; se confirma montaje SQL pendiente. Manual T05 contiene
  procedimiento reproducible y petición concreta a Juan Carlos: coordinar montaje de consultas,
  cuenta/permisos de lectura y revisión. No son necesarias sus credenciales personales.
- Sin commit/push/PR/merge o cambios del Project. Su preparación de automatización continúa
  incompleta; no se confunde CI preparada con tarjeta automatizada ni issue terminada.

## 2026-12-03 · T05: publicación autorizada como borrador

- El usuario confirma envío de la petición a Juan Carlos y autoriza commit/push y preparar PR.
  Se conserva la rama exclusiva T05 y destino main. No se hace merge ni se cierra la issue.
- Decisión: PR en borrador con `Refs #5`, explícitamente incompleta hasta coordinar montaje
  SQL/cuenta y verificar Compose. Revisión principal prevista: Juan Carlos; no se presenta
  el borrador como listo para aprobar. Manual de reproducción en `docs/verification/T05.md`.
- Se publica solo código, fixtures ficticias y documentación de T05, más su integración de
  pruebas/CI. Sin originales, `.env`, credenciales, imágenes o informes locales de integración.
- La CI remota de la cabecera y el enlace de PR se verificarán después de publicar; no se
  infiere su resultado del éxito de las 125 pruebas locales ni de otras PR del proyecto.

## 2026-12-03 · T05: extracción sobre Olist real y permiso de montaje

- El usuario solicita prueba real y comunica autorización de Juan Carlos para añadir el
  montaje SQL; pide usuario de lectura y deja revisión para mañana. Se añade solo el
  montaje autorizado en Compose, sin modificar scripts T03/T04 ni dashboard.
- Ensayo aislado con los nueve originales verificados montados en solo lectura: importador
  T03, controles T04, extractor y CLI T05 con usuario temporal solo SELECT. Credenciales en
  `.env` por ejecución, ignorado/protegido; no se prepara un usuario permanente o `.env` raíz.
- Run final `477a8b3962b54464a9d7053b347aad69`: correcto también para el servicio ETL de
  Compose aislado. 96.478 pedidos / 110.197 artículos / 100.756 pagos; importes exactos contra
  MySQL independiente y evidencia T01. 14 bloqueos y ocho diferencias T04 a cero.
- Preparación corrigió un uso incorrecto de `Path.open`; otro intento falló por opción
  Compose no soportada y se repitió con éxito. No se atribuyen a datos o extracción.
- Recursos temporales eliminados, originales sin cambios y contenedores previos conservados.
  Logs con posibles referencias individuales permanecen ignorados. No se publica output T06.
- Suite de 125 tests, lint y OpenSpec correctos. Manual T05 conserva pasos, efectos, fuentes,
  resultados y límites. Cambios aún locales; sin nuevo commit/push/PR/merge de esta sesión.

## 2026-12-03 · T05: defecto de permisos de fixture detectado por CI

- Al revisar la dependencia de T06 se comprobó run `47207552428` de PR #18: Python
  Linux/Windows y OpenSpec correctos; Docker falló al leer el SQL temporal del smoke,
  antes de probar conexión. El usuario autoriza corregir T05 sin mezclarlo con T06.
- Causa investigada: fixture temporal privada 0700 y lector UID 10001. El éxito previo de
  Docker Desktop/macOS no equivalía a verificar permisos de un montaje en Linux nativo.
  Se reprodujo denegación/lectura entre dos UID dentro de un tmpfs Linux.
- Corrección limitada a SQL ficticio público, permisos explícitos sin escritura general,
  precomprobación de lectura y regresión Linux. `.env`/SQL real/permisos ETL intactos.
- Resultado local: 129 tests comunes y 24 en contenedor correctos; smoke con UID 10001,
  regresión de permisos, conexión rechazada y lock correcto; lint/OpenSpec correctos.
  Integración MySQL ficticia `0b67fd9d1cde4239aa8de5fe978505a0` correcta y retirada.
- Diferenciar preparación/lectura de conexión permite diagnosticar el fallo sin ocultarlo.
  Queda CP autorizado por separado y observar CI nueva completa; no se declara arreglado
  el job remoto solo por estas pruebas. Sin cambios en la rama T06 o mutaciones del Project.

## 2026-12-03 · T05: punto de extensión de lectura para T06

- David Lafuente (@davidlafuentem), con asistencia de OpenCode. El usuario pide avanzar
  T06 con conexión real a MySQL, manteniendo pequeños ajustes de ambas tareas separados.
- Se añade consumidor opcional dentro de la instantánea de `extract`: comportamiento
  anterior conservado, sin reglas T06 o publicación dentro de T05. Dos regresiones nuevas.
- Local: 131 pruebas correctas (26 ETL) y lint correcto. Integración conjunta ficticia T06
  `086293fbf1d64882ae898caa7af438c5` correcta: cuenta SELECT-only, mismo snapshot pese a
  commit concurrente y publicación válida. No se toca Compose ni la base del equipo.
- Documentación y pasos en `docs/verification/T05.md`. Cambios locales sobre `ab1d992`;
  sin nuevo CP/CI o merge. La revisión de PR #18 sigue pendiente.

## 2026-12-04 · T05: preparación de CP y revisión de Caro

- El usuario autoriza CP del ajuste y revisión de Caro (@carovasq); confirma expresamente
  pasar PR #18 de borrador a lista para revisión. T06 se publica por separado y depende
  del callback T05, sin incorporar sus commits. No se autoriza merge ni cierre de issues.
- Se observará CI de la cabecera nueva, incluida Docker/MySQL, sin reutilizar como actual
  la CI de `ab1d992`. Los resultados locales y Olist están identificados en el manual T05/T06.

## 2026-12-07 · T02 / PR #19: conflicto y correcciones de revisión de apoyo

- David Lafuente (@davidlafuentem), con asistencia de OpenCode. Se atiende el comentario de
  Juan Carlos (@jcxk): actualización local desde main `3236e81`, conservando las entradas T02
  y T05 completas. Fusión preparada sin commit sobre `5ba629f`, sin reescritura de historia.
- La guarda anterior aceptaba cross-spawn 7.1.0/7.1.1. Regresión nueva reproducida con fallo
  en 7.1.0 antes de corregirla; ahora exige >=7.1.2 estable dentro de la rama 7. Override/lock
  intactos. Se precisan notas upstream, comandos seguros y ubicación de pruebas Node.
- Local macOS: cuatro tests Node correctos y uno Windows omitido; npm audit sin avisos conocidos,
  tres cambios OpenSpec válidos, 131 tests Python y Ruff correctos. Entorno dev exclusivo desde
  lock; primer setup sin Python 3.12 en PATH corregido seleccionando el intérprete existente.
- Workflow combinado conserva Docker/MySQL de T05: ahora hay cinco jobs. CI nueva, Windows,
  Docker/MySQL de esta revisión y aprobación de Carolay pendientes; la CI verde anterior no
  valida estos cambios. Pasos y evidencia en `docs/verification/T02.md`.
- Sin commit/push, comentarios remotos, merge o cambio de tarjetas. Automatización Project
  incompleta; no se implementa dentro de este mantenimiento. PR #20/T06 permanece separada.
- Tras la preparación y sus pruebas, el usuario autoriza CP en la rama existente de PR #19:
  commit de integración local y correcciones, push normal y observación de los cinco controles
  de CI para la nueva cabecera. Sin publicación de comentarios ni merge; revisión de Carolay
  todavía pendiente. No se atribuye a esta revisión la CI verde de la cabecera anterior.

## 2026-12-07 · T06 / PR #20: correcciones tras revisión de apoyo

- David Lafuente (@davidlafuentem), con asistencia de OpenCode. El usuario solicita corregir
  los hallazgos de Juan Carlos. Incorporación local de main `b546e38` sobre T06 `b3f1261`, sin
  commit: se conservan íntegros los bloques T02/T05/T06 de ambas bitácoras. No se modifica la
  API T05, SQL T04, Compose, dashboard ni almacenamiento compartido.
- CLI con motivos controlados, errores arbitrarios redactados y callback T06 que conserva
  `QualityError` después del rollback/cierre T05. Importación/imagen de una sola revisión,
  sin worktree externo, `PYTHONPATH=etl` o build contexts nombrados. Se prueba código instalado.
- Regresiones por motivo, cero negativo, conciliación vacía/nulos, metadatos de cursor ausentes,
  marcadores residuales y comentarios SQL finales. UTF-8 explícito y hashes con rutas correctas.
  Se comprobó en memoria que quitar rango/notación hace fallar sus regresiones aunque haya otro
  bloqueo posterior. Se documenta timeout inicial 120 s para Olist sin cambiar el default T05.
- Resultados finales: **178 tests comunes, 47 T06 en Mac y 47 T06 en Linux UID 10001 correctos**;
  Ruff y cuatro cambios OpenSpec correctos. Cuatro tests Node correctos, batch Windows omitido;
  npm audit sin avisos conocidos. MySQL ficticio final `acef722056244e18bf1885efdf9d7fdf` correcto,
  3/4/3 registros y 42.00/3.00/33.00 BRL, motivos del CLI real verificados, salida previa intacta
  y recursos temporales retirados; fuentes actuales contrastadas con hashes del informe.
- Errores durante preparación: indentación de un test corregida; primer arnés instalado buscaba
  consultas en `/app/queries`, se corrigió pasando `/queries` explícitamente. Falló antes de
  publicar por ese CLI y retiró recursos. Dos integraciones posteriores correctas, última con
  guarda SQL final; no se ocultan los intentos fallidos ni se atribuyen a datos reales.
- Procedimiento vigente y límites en `docs/verification/T06.md`. Olist no repetido; Windows,
  Compose/lector final y recuperación fuera de fixtures pendientes. Cinco jobs heredados en CI,
  pero el job Docker T05 no ejecuta el arnés conjunto T06. CI de nueva revisión/revisión humana
  pendientes; no se declara terminada #6. Sin CP, comentarios remotos, merge o cambios de Project.
- Después de revisar resultados y límites, el usuario autoriza CP de estas correcciones en la
  rama existente de PR #20. Se prepara el commit de integración local y correcciones y push normal,
  sin reescritura de historia; se observarán los cinco jobs del nuevo SHA. No se autoriza modificar
  la PR, publicar comentarios, cerrar #6, hacer merge ni cambiar tarjetas/configuración.

## 2026-12-07 · T08: el dashboard lee la publicación real de T06

- Objetivo: conectar el dashboard a la publicación de T06 y completar lo que T01 pide mostrar.
  Base `0f0c524`, rama `feat/8-real-generation-indicators`. No se tocan SQL de Juan Carlos,
  extracción ni publicación de David, Compose ni el dataset.
- Lector nuevo: `actual.json` se lee una vez por carga; los CSV salen de `generaciones/<id>/`;
  el manifiesto identifica la generación y sus hashes, tamaños y filas se comprueban antes de
  calcular. Con selector no se buscan CSV sueltos como sustituto. Si la generación activa falla y
  ya había una leída y válida, se sigue mostrando identificada como anterior.
- Conciliación: las sumas del dashboard se comparan con `totales_brl` del manifiesto, que T06 ya
  contrastó con consultas independientes del origen. Si no cuadran, no se muestran cifras: un hash
  correcto no garantiza que leer el archivo dé las mismas sumas.
- Cobertura que faltaba: estados con pedidos sin registro de pago se marcan en el gráfico y los
  que no tienen ninguno se nombran aparte, porque su importe es «No disponible» y no cero; los
  meses que la selección o los datos no cubren enteros salen con el punto hueco. Un periodo con el
  inicio posterior al fin es un error explicado, no cero pedidos.
- Decisión sobre la demostración: sin selector se siguen viendo las fixtures —criterio de T07—,
  pero el aviso empieza por el literal «No hay datos válidos disponibles» que acordamos con T06.
  Si la carpeta la fija `DASHBOARD_DATA_DIR`, no se pasa a la demostración: se da el error.
- Referencias usadas, ninguna propia: los siete casos de aceptación de T01 y el manifiesto de T06.
  Una prueba publica con `etl/publication/store.py` —sin modificarlo— y lee esa carpeta con el
  dashboard, así que el formato del manifiesto se comprueba contra el módulo real, no supuesto.
- Pruebas: **110 del dashboard y 217 del repositorio**, con Ruff correcto; `dashboard` entra en el
  lint compartido. Nuevas: protocolo de generación, casos de T01, publicación conjunta con T06,
  lo que dibujan los gráficos y la página entera con el arnés de Streamlit, que en T07 no tenía
  ninguna prueba automática.
- Pendiente y no afirmado: no se ha ejecutado el recorrido con Olist real. Publicar desde MySQL y
  contrastar un intervalo y un estado con SQL necesita Docker, el dataset y la base importada; va
  en #9 y #10. Las cifras comprobadas son de datos ficticios.
- Para David: `docs/development.md` sigue diciendo que el lector T07/T08 está pendiente, y
  `AGENTS.md` pide una entrada en «Cambios por PR» del README, sección que ya no existe tras la
  reestructuración de T02. Los dos textos son tuyos; se señalan en la PR en vez de editarlos.
- Evidencias, con lo ejecutado y lo pendiente paso a paso, en `docs/verification/T08.md`.

## 2026-12-07 · T08: respuesta a la revisión de jcxk

- Revisó `941701d` como comentario, sin aprobar ni pedir cambios, avisando de que no era revisor
  asignado. Comprobó indicadores, filtros, grano y nombres del manifiesto, y dejó claro que
  ninguno de sus puntos daba cifras erróneas con una publicación correcta de T06. Aun así,
  cuatro eran defectos reales. Los nueve están corregidos.
- Defectos reales: las fixtures podían volver como «generación anterior» perdiendo el aviso de
  datos ficticios; faltando `bytes`, `filas` o `totales_brl`, la comprobación se saltaba en vez
  de bloquear; la generación no quedaba fijada aunque el README y la evidencia lo prometían
  —Streamlit relee la página en cada filtro—; y el importe pasaba por `float`, con `-0.00`
  aceptado donde T06 lo bloquea.
- Lo corregido se construyó al revés de lo habitual: primero la prueba que reproduce, después el
  arreglo. De los 21 casos nuevos, 19 fallan si se quita el arreglo; se comprobó quitando los
  tres archivos corregidos y volviéndolos a poner. Los otros dos se conservan diciendo lo que
  son: uno cubre un paso que la evidencia daba por probado sin prueba, y el otro fija una regla
  que se cumplía por casualidad. No se presenta como reproducción lo que no lo es.
- Decisión de alcance: fijar la generación cambia el comportamiento que T07 daba por bueno, así
  que ahora la pantalla anuncia la generación nueva y ofrece un botón, en vez de cambiar de datos
  a mitad de una consulta. La comprobación de hashes **no** se hace en cada interacción: serían
  25 MB releídos por clic con Olist real, y la caché ya los comprueba al leer.
- Aviso honesto sobre el punto del `Decimal`: ninguna cifra publicada cambia, porque la suma ya
  se hacía en céntimos enteros. Lo que cambia es que la regla se cumple por construcción y que
  el importe se escribe con dos decimales en la tabla y en el CSV descargado.
- Resultados: **131 pruebas del dashboard y 238 del repositorio**, con Ruff correcto. El comando
  Docker del README montaba solo `dashboard/`, así que las pruebas del contrato fallaban y la de
  publicación se saltaba en silencio por `importorskip`; ahora monta el repositorio y el import
  es normal.
- Pendiente igual que antes: el recorrido con Olist real sobre Docker y el contraste con SQL
  (#9 y #10). Las cifras comprobadas siguen siendo de datos ficticios, y la revisión no movió
  ninguna de las siete de T01.
- Respuesta punto por punto en `docs/verification/T08.md`. No se publican comentarios ni se
  cierra #8 sin autorización.

## 2026-12-07 · T10: inicio desde main actualizado y revisión de dependencias

- David Lafuente (@davidlafuentem), con asistencia de OpenCode. El usuario solicita comenzar
  #10 tras hacer pull. Se actualiza main por avance directo a `126e9ca` y se crea worktree/rama
  `test/10-mac-delivery-verification`, sin tocar las ramas de entregas previas. T06/T08 ya están
  integradas; T09/Windows sigue abierta con Carolay. No se declara terminada la revisión de PR #21
  iniciada previamente; se inspecciona el estado integrado y su revisión registrada en GitHub.
- Preparación local Mac arm64/macOS 27.2.1, Python 3.12.11, Docker Engine 29.6.1, Compose 5.3.0,
  Task 3.54.0. `.venv` propia desde el lock dev, pip check correcto, npm sin scripts de instalación.
- Baseline: **240 tests correctos**, siete escenarios y tres controles T01 correctos, Ruff correcto,
  cuatro cambios OpenSpec válidos; cuatro tests Node correctos, batch Windows omitido explícitamente,
  npm audit sin avisos conocidos. CI main `47803301524` completa/correcta para `126e9ca`.
  Son pruebas ficticias y CI de componentes; no recorrido real conjunto Olist/Compose.
- Bloqueo verificado en lectura: Compose construye la imagen de diagnóstico T05 y no ejecuta
  el publicador T06. No se cambia infraestructura de Juan Carlos desde esta issue sin acordar
  propietario/alcance. Pendientes configuración final, salida/permisos, evidencia Windows,
  contraste SQL de filtros, licencia en origen y explicación conjunta del equipo.
- Procedimiento y matriz de aceptación inicial en `docs/verification/T10.md`, enlazado desde
  README. Readiness Project incompleta y tarjeta #10 observada Todo; activación/excepción temporal
  pendientes de acuerdo. Sin mutaciones del Project, servicios compartidos o recursos cloud.
- No se copian originales/credenciales, no se arranca Compose y no se importan/publican datos.
  Sin commit/push/PR, comentarios remotos o merge. Siguiente paso: acordar integración Compose
  con Juan Carlos y coordinación de evidencia T09 antes de afirmar verificación global.

## 2026-12-07 · T10: integración Compose acordada y recorrido real en Mac

- David Lafuente (@davidlafuentem), con asistencia de OpenCode. El usuario comunica el acuerdo
  con Juan Carlos para realizar nosotros la integración y autoriza implementarla. Alcance T10:
  conectar bloques existentes, preparar cuenta/almacenamiento exclusivos, probar y documentar;
  sin cambiar SQL productivo, esquemas, indicadores, dashboard o datos originales.
- Compose ejecuta T06 con una cuenta SELECT-only separada. Root queda en servidor/provisión;
  lector sin credenciales y salida `ro`. Se rechazan cuentas existentes con otros privilegios,
  sin reset/reparación automática. Inicialización root solo de una raíz vacía, UID/GID 10001,
  sin recursión ni permisos generales. Task construye base T05/publicador en orden; `task demo`
  completa importación, comprobaciones, publicación y dashboard. Configuración de ejemplo se
  rechaza antes de arrancar; entornos, puertos y directorios de revisión son aislables.
- Baseline final: **244 tests Python**, **28 Bats**, Ruff, ShellCheck y **5 cambios OpenSpec**
  correctos. Los cuatro tests nuevos de permisos no cambian ownership real del host; Bats
  simula MySQL. La integración usa procesos/contenedores reales y comprueba los códigos precisos.
- Primer arnés ficticio falló por no añadir al path el directorio que prepara Streamlit CLI:
  se corrigió el arnés, no la aplicación, y se exige revisar excepciones antes de mover filtros.
  La limpieza pasó también en el fallo. Repeticiones ficticias `2b79cf2760b54c03ac2cc6fa8cfee786`
  y final con espacios `b47523eaa3e14813a375cb3f3169b08b` correctas. Negativo controlado explica
  fallo T04 sin cambiar la generación anterior; DML del lector denegado 1142 y montaje ro EROFS 30.
- Olist real con `task demo`: runs `cb1e10a8f154494c8b994dfd120952db` y final con rutas con espacios
  `fcb1166dc7694b7d837dfc1a47311e89`, ambos correctos. Se importaron copias idénticas propias de
  los nueve originales verificados; originales intactos. **96.478 pedidos / 110.197 artículos /
  100.756 registros de pago**, **15.422.461,77 BRL en pagos**. Dos generaciones con iguales CSV,
  reinicio conservado y recursos Docker exclusivos retirados. Evidencia por revisión/huellas en
  `.artifacts/t10-compose/<id>/result.json` ignorado; no se publican credenciales, CSV ni informes.
- Cinco indicadores de la interfaz coinciden con SQL independiente en población completa, SP,
  enero 2017 y enero 2017/SP. Se ejecuta AppTest dentro del contenedor lector real y se generan
  cuatro gráficos por selección. No equivale a inspección visual en navegador ni a contrastar
  por separado todos sus puntos/categorías reales; ese pendiente se conserva explícito.
- Guía única de uso actualizada, README/AGENTS enlazados y acuerdo físico sin estados obsoletos.
  Procedimiento y valores observados: `docs/verification/T10.md`; oráculo SQL solo para pruebas,
  sin sustituir el contrato T01. Nuevos comandos no despliegan ni publican recursos remotos.
- Pendientes: revisión visual/gráficos, Windows T09 de Carolay, licencia contrastada en origen,
  explicación conjunta y revisión/publicación autorizadas. CI main anterior no valida este diff.
  Readiness Project incompleta y tarjeta Todo sin modificar. Sin commit, push, PR, comentarios,
  cambios de secrets/settings o merge. No se cierra ni se marca Done #10.
- Después de revisar resultados y límites, el usuario autoriza CP en la rama T10. Se prepara
  publicación únicamente de código, fixtures de prueba y documentación; CSV originales/salida,
  credenciales e informes permanecen ignorados. No existe PR T10 y no se autoriza abrirla con CP;
  el push de esta rama por sí solo no activa el workflow actual. Revisión e integración quedan
  pendientes, sin cerrar #10 ni cambiar tarjetas, configuraciones o secretos.

## 2026-12-07 · T09: recorrido completo con Olist real en Windows

- Ejecutados los siete pasos de #9 en Windows 11 con Docker 29.10.1 y Compose v5.8.1, desde un
  clon nuevo en una ruta con espacio. Dos llevan matiz: la publicación de T06 se lanza a mano,
  porque Compose no tiene servicio para ella, y la pantalla se comprobó con el runtime de Streamlit
  dentro del contenedor, sin capturas de navegador.
- Aislamiento: en la máquina ya había un MySQL del proyecto con Olist importado, y reimportar ahí
  habría exigido destruir ese volumen, que el paso 6 prohíbe. Todo el recorrido se hizo en un
  proyecto Compose aparte (`olist-t09`, puertos 3307 y 8502, volumen propio); del entorno del
  equipo solo se leyó. Al terminar se retiraron contenedores, red, volumen y clon.
- Revisión verificada `49bd22f`. Mientras corría el recorrido, jcxk integró la PR #21 (merge
  `126e9ca`, 10:45 UTC; las ejecuciones de la ETL son de las 10:57 y 10:58), y comprobado después
  los dos árboles son idénticos: lo verificado es exactamente lo que `main` tiene hoy.
- Resultado: dataset verificado (10,7 s), nueve tablas importadas (18,7 s) con los recuentos
  canónicos, comprobaciones de T04 sin una sola diferencia, ETL dos veces (22,6 y 23,2 s) con los
  mismos recuentos e importes y la primera generación intacta, y dashboard `healthy` sirviendo con
  `output` en solo lectura.
- **Lo que esto cierra de T08**: los cinco indicadores coinciden con consultas SQL independientes
  sobre las tablas de origen, sin filtros y con la selección `SP` + compras de 2017, al céntimo y
  a la unidad. 96.478 pedidos, 93.358 personas, 3,00 % repiten, 15.422.461,77 BRL y 6,77 % tardías
  con 8 excluidas; y 17.071 / 16.555 / 2,87 % / 2.428.416,08 / 3,81 % en la selección.
- Un fallo propio, registrado por si le pasa a alguien más: en Git Bash los argumentos que
  empiezan por `/` se reescriben a rutas de Windows, así que el contenedor recibía
  `--output-dir "C:/Program Files/Git/app/output"`. La ETL estaba bien; desde PowerShell publica a
  la primera. Propuesta de frase para la guía de Docker, pendiente de acordar con Juan Carlos.
- Huecos que solo se ven haciendo el recorrido, con responsable en la evidencia: Compose no tiene
  servicio para publicar (hay que construir y lanzar la imagen de T06 a mano), `task demo` acaba
  en los recuentos, el manifiesto publica `revision: null` porque el contenedor no ve `.git`, y
  `.env.example` no documenta `COMPOSE_PROJECT_NAME`, que es lo que permite una revisión aislada.
- No se corrigió código de nadie: los defectos los arregla quien tiene el bloque. No se tocó el
  volumen ni el `.env` del equipo, ni se publicaron identificadores de pedido o de vendedor.
- Revisión de jcxk sobre `df4fb59`: reprodujo las cinco cifras con SQL propio en Mac y señaló que
  el paso 4 no era reproducible con lo escrito y que faltaba evidencia de los cuatro gráficos.
  Las dos cosas estaban bien vistas, así que se repitió el recorrido entero en un entorno nuevo:
  ahora la evidencia lleva las órdenes literales de la publicación y los cuatro gráficos
  contrastados con SQL, serie a serie, sin filtros y con dos selecciones.
- De esa segunda vuelta sale un fallo nuevo, anotado para David: una de cinco publicaciones se
  bloqueó con «T04 source blocking checks failed», sin publicar nada y sin reproducirse después.
  El mensaje culpa a los datos, que están bien.
- Procedimiento, tiempos y tablas en `docs/verification/T09.md`.

## 2026-12-07 · T03: `task demo` llega hasta el dashboard
- Cierra tres huecos que T09 encontró en la parte de Compose: no había servicio para publicar,
  `task demo` acababa en las comprobaciones de T04 y `.env.example` no documentaba
  `DASHBOARD_HOST_PORT`, `ETL_TIMEOUT_SECONDS` ni `COMPOSE_PROJECT_NAME`.
- Nuevo servicio `publisher` (perfil `etl`) sobre la imagen de T06, sin tocar su código, y tareas
  `etl:build`, `etl:publish`, `dashboard:up` y `dashboard:stop`. `task demo` termina con el
  dashboard leyendo la generación recién publicada. El servicio `etl` de diagnóstico de T05 se
  mantiene.
- `ETL_TIMEOUT_SECONDS` vale 120 por defecto en Compose (el código usa 10, insuficiente para Olist).
- Comprobado en Mac (colima) con la base ya importada: `task demo` en 55 s, publicación de
  96.478 / 110.197 / 100.756 filas, dashboard `healthy` en `127.0.0.1:8501` leyendo la generación
  activa. Repetirlo publica otra generación y conserva la anterior.
- `queries/README.md` deja escrito que nada puede ir detrás del `;` final y que las columnas de
  `blocking.sql` y `reconcile.sql` son interfaz de T06.

## 2026-12-07 · T10: reconciliación con #23 y preparación de PR

- David Lafuente (@davidlafuentem), con asistencia de OpenCode, incorpora main `a743a54` sobre
  la rama T10 publicada en `4e0672a`. Conserva las secciones completas de ambas bitácoras y la
  evidencia T09 de Carolay. Se mantienen `publisher`, `etl:publish`, diagnóstico T05 y comandos
  de Juan Carlos; `etl:run` es solo alias, no una segunda implementación.
- Contraste independiente ampliado a las series de los cuatro gráficos, ambos rankings y
  meses sin pedidos. Seis regresiones ficticias prueban discrepancias específicas. Resultados:
  250 tests Python, Ruff, 28 Bats, ShellCheck y 5 cambios OpenSpec correctos; tooling Node:
  4 correctos y 1 omitido por ser exclusivo de Windows.
- Recorrido ficticio final `cf41006e36734ea7a7cff653fba2e640` y real
  `8e3a1584c9874aa99691ab483f971db2`: correctos, mismas huellas de fuentes, SQL/gráficos/filtros,
  permisos exactos, repetición/reinicio y limpieza UUID comprobados. Datos reales y resultados
  detallados en `docs/verification/T10.md`; evidencia privada ignorada, no publicada.
- La primera captura mostraba solo carga: no era prueba visual. Se sustituye el método de
  captura por espera explícita de indicadores/gráficos. El PNG final de Chrome se inspecciona:
  contenido real renderizado; algunas etiquetas largas abreviadas. No se afirma prueba manual
  de usabilidad ni otra resolución. No se cambia el dashboard de Carolay.
- Declaración de autoría Olist/licencia CC BY-NC-SA 4.0 contrastada en la fuente Kaggle;
  procedencia actualizada sin confundir licencia del dataset y código.
- Pendientes: diferencias actuales de permisos/comandos en Windows, explicación conjunta,
  revisión de compañeros e integración. Readiness Project incompleta; tarjeta #10 Todo sin
  mutaciones. CI de main no valida este diff. Se prepara PR parcial con `Refs #10`.
- El usuario autoriza commit, push y abrir PR a main con Juan Carlos y Carolay como revisores,
  tras informar de historial remoto, notificaciones y ejecución de CI. Sin autorización de
  merge, cierre de issue, tarjetas, secretos o configuración. La CI del SHA que se publique
  se comprobará por separado; los resultados anteriores son locales con huellas verificadas.

## 2026-12-07 · T10: correcciones de migración tras revisión de Juan Carlos

- Revisión sobre `14c6e3a` de PR #24: Juan Carlos detecta incompatibilidad con `.env` y salidas
  anteriores. Se reproducen sin tocar su entorno: interpolación bloqueada sin credenciales lectoras,
  rechazo de salida no vacía y pérdida de selección del archivo al pasar un argumento de Task.
- David Lafuente (@davidlafuentem), con asistencia de OpenCode, corrige el ancla Compose para
  permitir inspección/parada sin lector configurado; publicar mantiene validaciones obligatorias.
  Task usa una única plantilla evaluada por tarea y exporta la misma ruta que interpola. La
  primera solución con `env:` global aún fallaba si existía otra exportación: una regresión
  reproduce ese conflicto y la solución final pasa. Se sustituye un merge de mapas YAML no
  aceptado por el parser de Task por un ancla escalar, sin duplicar la orden autorizada.
- Preparación prueba acceso real en un hijo UID/GID 10001, sin grupos suplementarios; reutiliza
  salidas accesibles sin cambiar permisos/contenido y solo inicializa una raíz vacía inaccesible.
  Montajes reales `c0006037698d4e358c072e932017a276`: correctos en volumen Linux aislado y bind
  del host; conservación y denegación específica verificadas, volumen retirado. No acredita
  un host Linux nativo completo ni Windows. Se documenta el efecto del modo 0700 para el host.
- Primer demo con archivo de ejemplo se detiene antes de Docker; backups y mensajes usan la
  ruta elegida. SQL de revisión aporta posición del ranking y detecta desempates incorrectos.
  Se actualizan migración y referencias a T09 preservando su evidencia histórica.
- Comprobaciones locales: 263 tests Python correctos, Ruff correcto; 28 Bats, ShellCheck y 5
  cambios OpenSpec correctos. Recorridos Compose finales ficticio `878afda541e0477db2fa7c564fd19318`
  y real `78e16706ac3b48aba1cdc10f351ed5a2`: correctos, huellas de fuentes coincidentes y limpieza
  UUID comprobada. Captura final real inspeccionada: cinco indicadores y cuatro gráficos completos,
  con las limitaciones visuales de T10. Guía, informes identificados y resultados en `docs/verification/T10.md`.
- La CI de `14c6e3a` pasó cinco jobs, pero no verifica estas correcciones locales. El usuario
  autoriza CP de la corrección en la misma rama; no incluye comentarios, solicitud de revisión,
  cambio de tarjetas o merge. Pendientes: observar CI del nuevo SHA, revisión de compañeros,
  Windows actual y explicación conjunta del equipo.

## 2026-12-07 · Guía «Cómo funciona» para alumnos
- Nueva guía `docs/como-funciona.md`: explica por dentro las cuatro etapas con diagramas Mermaid
  y cifras reales de `data-v1`, cada una con su fuente en las verificaciones.
- Se centra en lo que merece la pena aprender: origen reproducible, regla de grano (pedido
  ficticio `o1`: 33,00 frente a 66,00 BRL), bloqueos frente a avisos, conciliación, publicación
  todo o nada, dinero exacto, filtros y mínimo privilegio.
- Es explicativa: no copia fórmulas ni reglas de T01, las enlaza. El `README.md` sigue mínimo,
  como pide `AGENTS.md`; solo gana un enlace a la guía.
