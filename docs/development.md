# Entorno y comandos comunes · T02

David Lafuente (@davidlafuentem), con asistencia de OpenCode. Reutiliza infraestructura de Juan
Carlos y dashboard de Carolay sin modificar sus dependencias, Dockerfile o código.

## Acuerdo T02–T11 y fuentes autorizadas

- Python **3.12**, entorno `.venv` por worktree. EDA: pandas, **Matplotlib**, ipykernel, nbclient,
  nbformat. Plotly permanece en el dashboard, no forma parte del perfil EDA.
- Dependencias directas EDA/dev: `requirements/eda.in` y `requirements/dev.in`.
- pandas conserva su fuente actual en `dashboard/requirements.txt`, incluida como constraint,
  no copiada. Un constraint restringe versiones: no instala por sí mismo Streamlit o Plotly.
- `requirements/*.lock` son derivados con versiones exactas transitivas y marcadores de
  plataforma, generados con uv 0.12.19 para Python 3.12. Son perfiles diferentes: sus versiones
  transitivas pueden diferir; ejecutar y registrar siempre el perfil documentado. No editar locks
  manualmente ni afirmar equivalencia de entornos solo por compartir dependencias directas.
- Datos/indicadores: especificación T01 enlazada en AGENTS.md. Hashes de entrada: `data/SHA256SUMS`.
- Servicios ratificados: `mysql`, `etl` (diagnóstico), `publisher` y `dashboard`; herramientas `fetch`/`importer`. Se conservan
  `data/raw/` y `output/`; el acuerdo físico de generaciones figura en la sección siguiente. T02 no
  implementa ETL ni cambia Compose. El nombre del notebook de T11 es `analysis/olist_eda.ipynb`.

<a id="publicacion-csv"></a>

## Acuerdo de publicación y lectura de CSV · T06–T07/T08

**Diseño autorizado el 2026-12-03; publicación T06 y lector T08 implementados e integrados.**
T10 conecta el recorrido Compose y verifica su comportamiento. Resultados y limitaciones de cada
entorno se conservan en [T10](verification/T10.md) y [T09/Windows](verification/T09.md); no se
presenta una prueba ficticia o de componente como verificación completa del entorno final.
Esta sección es la fuente del acuerdo físico de rutas y selección. Las columnas, reglas de
validación y exigencias de trazabilidad siguen únicamente en la especificación T01. La
aceptación del diseño no se confunde con verificación de una plataforma; las implementaciones
se entregaron en T06/T08 y las evidencias del recorrido final se registran por entorno.

Una **generación** es el conjunto de tres CSV preparado y validado en una misma ejecución.
El fichero `actual.json` es un selector de carpeta, no una prueba de validación ni un dato
de negocio. No se guarda en MySQL ni en una variable de entorno.

```text
output/
├── actual.json
└── generaciones/
    ├── ejecucion-001/
    │   ├── pedidos.csv
    │   ├── articulos.csv
    │   └── pagos.csv
    └── ejecucion-002/
        ├── pedidos.csv
        ├── articulos.csv
        └── pagos.csv
```

Ejemplo **ilustrativo**, no un fichero generado por T02: `output/actual.json` contiene
`{"generacion": "ejecucion-002"}`. La clave `generacion` identifica un único nombre de
carpeta dentro de `output/generaciones/`; no es una ruta libre. El identificador usa
minúsculas ASCII, números, guion o guion bajo, empieza por letra o número y es único
por ejecución. No admite barras, puntos, rutas absolutas ni enlaces fuera de esa carpeta.

### Responsabilidades y secuencia acordadas

1. **T06 (David)** prepara los tres archivos en una carpeta nueva de trabajo, sin tocar
   generaciones publicadas. Una generación publicada no se vuelve a modificar.
2. T06 valida los tres CSV según T01 y registra su trazabilidad para esa misma ejecución.
   Solo después deja disponible la carpeta completa `output/generaciones/<id>/`.
   El formato ejecutable procede de `etl/publication/store.py`; el lector T08 comprueba esa
   interfaz. No se inventa otro esquema de indicadores o datos desde la documentación.
3. T06 prepara un JSON temporal **junto a `actual.json`, en el mismo sistema de archivos**,
   lo cierra y sustituye `actual.json` mediante una operación de reemplazo. No escribe
   progresivamente sobre el selector en uso. Si la preparación/validación/reemplazo falla,
   no activa el conjunto nuevo ni altera el selector anterior.
4. **T07/T08 (Caro)** comprueba el identificador y lee los tres CSV de esa misma generación,
   fijada durante la sesión. Cambiar filtros no cambia de generación; si el ETL activa otra,
   se avisa y el usuario puede pedirla con el botón de la pantalla. La caché distingue su identidad.
5. Si todavía no hay selector, muestra «No hay datos válidos disponibles». Si el selector
   es ilegible o señala una carpeta incompleta/inválida, informa del error sin mezclar
   archivos ni buscar silenciosamente CSV sueltos en `output/`. Puede conservar una
   generación anterior ya cargada y válida, identificándola como anterior.
6. T06 debe impedir dos publicadores simultáneos mediante exclusión mutua sobre el
   almacenamiento compartido, desde la preparación hasta la activación. La elección del
   mecanismo y su recuperación tras interrupción se implementan y prueban en T06; no se
   considera resuelto por usar identificadores distintos o por sustituir el selector.
7. No se eliminan automáticamente generaciones anteriores: un lector puede seguir usando
   una de ellas. Limpieza y recuperación operativa requieren un procedimiento acordado;
   no forman parte de esta actualización documental.

En Compose, `./output` se monta por defecto en `/app/output`: ETL con escritura y dashboard
con lectura solamente. `OLIST_OUTPUT_DIR` permite una carpeta exclusiva para revisión. T10 conecta
el publicador y la comprobación de acceso como UID/GID 10001, con preparación solo de una raíz
vacía inaccesible; reutiliza las salidas ya accesibles sin cambiar sus permisos. No cambia recursivamente salidas
existentes ni activa un escritor nuevo contra un lector antiguo. El modo Compose exige una
publicación; el modo demostración independiente de T07 sigue identificado como ficticio.

### Qué queda por comprobar en cada entorno

T06 implementa preparación, validación, trazabilidad, exclusión y activación; T07/T08 implementa
lector y mensajes. Sus pruebas ficticias no sustituyen el recorrido de cada plataforma.
T10/Mac y T09/Windows registran recursos, permisos, montajes, lectura de una generación,
conservación ante fallo y reinicio, y los contrastes con origen real. T09 ya aporta el recorrido
Windows de su revisión histórica; siguen pendientes las diferencias actuales de cuenta,
permisos y comandos de T10. Recuperación fuera de fixtures no queda acreditada por esos recorridos.
El reemplazo del selector
no garantiza durabilidad frente a pérdida eléctrica o soporte NFS/SMB.

## Instalación local

Prerrequisitos: Python 3.12 y Task; Node >=20.19 solo para OpenSpec. No se instala ningún
intérprete automáticamente ni se modifica el Python global. Docker solo se necesita para las
operaciones de infraestructura ya existentes, no para el notebook.

**Modifica entorno local y descarga paquetes**, sin originales ni MySQL:

```bash
task eda:setup       # perfil mínimo EDA; usar en el worktree de T11
```

Para desarrollo y todas las pruebas Python del equipo:

```bash
task python:setup   # perfil dev: EDA + dependencias existentes de dashboard + pytest/Ruff
```

Por defecto usa `python3.12` en Mac/Linux y `py -3.12` en Windows. Si el intérprete existe en
otra ruta, pasar `HOST_PYTHON` a Task con su ejecutable. No reutilizar una `.venv` enlazada a otra
sesión. Un entorno incompatible se rechaza sin borrarlo; resolverlo de forma explícita, sin
eliminar archivos ajenos. El bootstrap es repetible y no purga paquetes extra de una `.venv`
existente: para verificar el perfil mínimo, usar un entorno nuevo; el manifiesto registra los
paquetes reales, no los presupone.

Las versiones de parche pueden variar entre Mac y CI dentro de 3.12; el registro conserva el
parche utilizado. No se afirma identidad binaria entre plataformas. Los locks fijan versiones
pero no hashes de distribución; revisión de dependencias y políticas de suministro siguen
siendo necesarias. Actualización controlada (descarga metadatos; no despliega):

```bash
uv pip compile --universal --python-version 3.12 requirements/eda.in --output-file requirements/eda.lock
uv pip compile --universal --python-version 3.12 requirements/dev.in --output-file requirements/dev.lock
```

Revisar el diff y repetir pruebas antes de promover un lock nuevo. uv es una herramienta del
mantenedor para generar locks, no requisito para ejecutar el proyecto.

## Ejecución del notebook

Primero preparar los originales mediante el procedimiento de T03 (`task data:fetch`, descarga
explícita). `eda:run` **no llama a ese comando ni lee `.env`**.

```bash
task eda:run
```

- Comprueba cada CSV listado en `data/SHA256SUMS` y el notebook de T11 antes de iniciar kernel.
- Usa el Python de `.venv`, kernelspec temporal y kernel nuevo; no registra kernels globales.
- Matplotlib inline produce PNG; se limpia el estado/salidas antiguos en la copia en memoria.
- Fallos o timeout abortan; no se aceptan etiquetas que oculten celdas o toleren errores.
- La recepción de salidas también es obligatoria: si el canal IOPub no completa su recepción
  en 30 segundos, falla la ejecución en vez de continuar con una advertencia y una copia parcial.
  Se comprueban texto stdout/stderr y PNG, no solo ausencia de errores en las celdas.
- Conserva el fuente, originales y ejecuciones anteriores. Escribe una nueva carpeta
  `.artifacts/eda/<run_id>/` ignorada por Git, con `olist_eda.executed.ipynb` y `run.json`.
- En errores de celda hay registro `failed`, sin notebook completo exitoso ni texto arbitrario
  de excepciones guardado. Un fallo de prerrequisitos sucede antes de iniciar una ejecución y
  se informa en terminal, sin crear un registro de ejecución ficticio.
- No copia `.env` ni reenvía tokens o contraseñas al kernel. Cachés Matplotlib/IPython se aíslan
  por ejecución. **No es un sandbox:** ejecutar solo notebooks de confianza; el código puede
  acceder al sistema/red por sí mismo. La política de T11 prohíbe descargas ocultas o modificar
  originales. La verificación posterior detecta cambios, pero no revierte código malicioso.

Ruta alternativa de datos: variable de entorno `OLIST_DATA_DIR` (no se carga desde `.env`).
Ejemplos de opciones, sin ejecutar descargas:

```bash
task eda:run -- --timeout 180
```

En Mac/Linux, `export OLIST_DATA_DIR="/ruta/verificada"`; en PowerShell,
`$env:OLIST_DATA_DIR = "C:\ruta\verificada"`. El notebook debe obtener la ruta de esa variable,
no copiar rutas personales en sus celdas. La carpeta de resultados permanece dentro del
worktree e ignorada por Git.

### Resultados versionados y trazabilidad

`run.json` conserva revisión, estado sucio y huella de trabajo, versión/hash del contrato,
hashes de entrada/notebook, versiones reales del entorno y resultado. No contiene rutas
personales absolutas ni valores de secretos. `analytical_validation: not_assessed` recuerda
que ejecución técnica no equivale a cifras o conclusiones aceptadas.

**No hay promoción automática.** T11 revisa conciliaciones, gráficos, texto y privacidad en la
copia ejecutada. Solo después, con el notebook fuente cerrado o sin trabajo sin guardar,
incorpora explícitamente los resultados agregados/PNG a `analysis/olist_eda.ipynb`, revisa el
diff y solicita revisión. T02 no copia resultados a ese archivo ni publica nada.

## Calidad y CI

```bash
task python:lint
task python:test
task python:manual  # genera fixtures positivas/de error para inspección visual; no usa Olist
```

Ruff comprueba herramientas nuevas, `tests/python/` y `etl/`, sin imponer formato nuevo al código de
otros bloques. pytest recoge `tests/python`, `docs/verification`, `dashboard/tests` y `etl/tests`; los tests
de T01 se conservan en su ubicación y se ejecutan también sus ejemplos. Las pruebas nuevas
usan notebooks/repositorios/CSV ficticios en carpetas temporales propias. No necesitan Olist,
MySQL, credenciales o descargas durante la ejecución. Crear commits sintéticos en fixtures no
modifica la historia del repositorio del usuario.

T05 mantiene el conector de MySQL exclusivamente en su imagen desde `etl/requirements.lock`;
no se instala en el perfil común dev/EDA. Acuerdo de responsabilidades y comandos ETL en
[etl/README.md](../etl/README.md#acuerdo-de-dependencias-y-controles-con-t02).

Se mantienen `task lint` y `task test` originales para ShellCheck/Bats: ejecutan contenedores y
pueden descargar imágenes locales. No se sustituyen silenciosamente por pruebas Python.

CI preparada en `.github/workflows/ci.yml`: Python 3.12 en Linux/Windows y OpenSpec, permisos
`contents: read`, sin secretos, acciones fijadas por SHA, sin Olist real o despliegue. Los jobs
descargan herramientas/dependencias. Con la visibilidad pública observada y runners estándar,
su cómputo es gratuito según la documentación de GitHub. No hay cachés persistentes de Actions,
subida de artefactos, runners de pago o despliegue. Si cambia la visibilidad/runner, revisar
facturación antes de activar. No se afirma ejecución remota hasta observarla. ShellCheck/Bats siguen como controles
locales existentes y no se anuncian como cubiertos por esta CI inicial.

Ampliación T05 preparada, pendiente de publicación y observación remota: job Linux
`ETL Docker / synthetic MySQL`, con build, unitarias sin red, smoke y MySQL efímero ficticio.
Solo ese job de integración arranca su propia base; los jobs Python no requieren MySQL.
No se ejecuta Compose ni se usan datos Olist/credenciales del equipo; no se suben imágenes o
artefactos. Las imágenes/paquetes pueden descargarse y consumen tiempo de los runners estándar.

## OpenSpec

CLI fijada en `package.json`/`package-lock.json`; configuración en `openspec/config.yaml`.
El override de seguridad en `package.json` fija la dependencia de ejecución de procesos de
OpenSpec; el lock registra su distribución e integridad. No retirarlo por actualizar el lock:
revisar primero los avisos y la compatibilidad. Motivo, alternativas y pasos de revisión en
[la reparación T02](verification/T02.md#reparacion-seguridad-openspec).
Instalación explícita local con descarga, sin scripts de instalación de dependencias:

```bash
npm ci --ignore-scripts --no-audit --no-fund
```

Validación sin telemetría (PowerShell: `$env:OPENSPEC_TELEMETRY = "0"`):

```bash
OPENSPEC_TELEMETRY=0 task spec:check
npm run tooling:test
npm audit --audit-level=high
```

Validar estructura no prueba corrección del negocio ni aprobación de compañeros. Los cambios
activos se mantienen sin archivar hasta la revisión/integración autorizadas.

`tooling:test` comprueba las versiones efectivamente instaladas, argumentos de procesos y
validación positiva/negativa con archivos ficticios temporales. En Windows añade una fixture
`.cmd` propia: no ejecuta comandos aportados por usuarios ni usa datos reales. En otros sistemas
esa comprobación se omite explícitamente, no se declara pasada.
`npm audit` consulta el registro npm y envía el árbol de dependencias para buscar avisos conocidos;
no envía datos de negocio ni publica código. Necesita red y su resultado puede cambiar con
nuevos avisos o fallos del servicio: cero avisos no demuestra ausencia de vulnerabilidades.
La ampliación de CI define estos controles en Linux y Windows con Node 24, manteniendo
el nombre de control existente `OpenSpec`; su ejecución debe comprobarse en la revisión publicada.
