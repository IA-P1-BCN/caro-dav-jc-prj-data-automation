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
