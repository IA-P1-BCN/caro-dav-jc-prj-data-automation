# Entorno Docker: MySQL e importación Olist (T03)

## Requisitos
- **Docker** con Compose v2:
  - macOS (Intel o Apple Silicon): Docker Desktop o colima.
  - Windows 10/11: Docker Desktop con WSL 2.
  - Revisad vosotros los requisitos y la licencia de Docker Desktop; aquí no se dan por supuestos.
- **Task** (go-task **3.45.3 o superior**; desde esa versión `cp`, `mv` y demás utilidades vienen
  integradas, también en Windows; comprobadlo con `task --version`):
  - macOS: `brew install go-task`.
  - Windows: `winget install Task.Task` o `scoop install task`.
  - Sin Task, cada comando tiene su equivalente abajo.
- No hace falta Python, cuenta de Kaggle ni credenciales para descargar el dataset.

## Primer arranque
| Paso | Task | Sin Task |
|---|---|---|
| 1. Crear `.env` (no sobrescribe) | `task env:copy` | copiar `.env.example` a `.env` |
| 2. Cambiar las contraseñas de `.env` | — | — |
| 2b. Comprobar configuración privada, sin conectar a MySQL | `task env:check` | `docker compose --profile tools run --rm --no-deps --entrypoint bash importer /scripts/configure-etl-reader.sh --check-only` |
| 3. Descargar y verificar el dataset | `task data:fetch` | `docker compose --profile tools run --rm --build fetch` |
| 4. Arrancar MySQL (espera a *healthy*) | `task db:up` | `docker compose up -d --wait mysql` |
| 5. Importar las 9 tablas | `task db:import` | `docker compose --profile tools run --rm importer` |
| 6. Ver recuentos (solo lectura) | `task db:counts` | `docker compose --profile tools run --rm --entrypoint bash importer /scripts/db-counts.sh` |
| 7. Comprobar las consultas de T04 (solo lectura) | `task queries:check` | `docker compose --profile tools run --rm --entrypoint bash importer /scripts/queries.sh check` |
| 8. Preparar lector, imágenes, salida vacía y publicar los CSV validados | `task etl:publish` | Secuencia única en `Taskfile.yml`; no usar el diagnóstico T05 como sustituto |
| 9. Arrancar dashboard que lee la generación publicada | `task dashboard:up` | `docker compose --profile dashboard up -d --build --wait dashboard` |

- `task demo` conserva/crea el archivo de entorno, comprueba los campos y hace los pasos 3–9.
  Antes hay que reemplazar las tres contraseñas de ejemplo. Se puede repetir: si las 9 tablas ya existen, se
  salta la importación (`SKIP_IF_IMPORTED=1`) en lugar de fallar. Una importación parcial sigue
  rechazándose.
- Cada ejecución publica una generación nueva y conserva las anteriores. `task dashboard:stop`
  detiene solo el dashboard; conserva MySQL y la salida. `etl:run` se conserva como alias de
  `etl:publish`, no como otra implementación. Los tiempos dependen de equipo, caché y datos:
  la observación de 55 s de #23 corresponde a colima con la base ya importada, no a una garantía.
- `task setup` hace los pasos 1 y 3.
- `task setup MODE=override` sustituye un `.env` existente. Antes guarda una copia en
  `.env.bak.<fecha>`, que también está en `.gitignore`.

## Conexión
- **Desde el host:** `127.0.0.1:${MYSQL_HOST_PORT}` (3306 por defecto). Solo escucha en localhost.
- **Desde otros contenedores:** host `mysql`, puerto 3306.
- **Bases de datos:**
  - `olist`: las tablas importadas.
  - `olist_staging`: zona temporal del importador; queda vacía tras una importación correcta.

## Qué hace la importación
1. Verifica los 9 CSV contra `data/SHA256SUMS`, el fichero versionado en el repo.
2. **Se niega a importar** si `olist` ya tiene alguna de las 9 tablas. No añade filas y no reemplaza nada.
3. Carga cada CSV en `olist_staging` con `LOAD DATA`. Cualquier advertencia de conversión detiene el
   proceso.
4. Comprueba que `COUNT(*)` coincide con las filas reales del CSV (registros, no líneas).
5. Mueve las 9 tablas a `olist` con un único `RENAME TABLE` atómico. Si algo falla antes, `olist` no
   se toca.

Arrancar o reiniciar servicios **nunca** importa ni borra datos.

## Publicación y acceso al dashboard (T10)

David Lafuente (@davidlafuentem), con asistencia de OpenCode en esta integración/documentación;
se conserva la guía e infraestructura originales de Juan Carlos y el dashboard de Carolay.
Integración de Compose coordinada con Juan Carlos por indicación del usuario.

- Configura contraseñas distintas para root, importación y lectura ETL. `MYSQL_ETL_USER` debe ser
  una cuenta nueva, distinta de root y de `MYSQL_USER`; por defecto `olist_reader`.
  `MYSQL_ETL_PASSWORD` admite 32 o más letras/números/guion/guion bajo; no se envía por argumentos.
  El esquema del recorrido integrado admite letras/números, sin comodines de privilegios SQL.
  El ejemplo usa `MYSQL_DATABASE=olist`; no cambies nombres sobre un volumen ya inicializado.
- `task db:reader` crea esa identidad si no existe, concediendo únicamente SELECT sobre el esquema.
  Si existe, solo acepta USAGE más ese SELECT exacto: no restaura contraseñas, revoca permisos,
  modifica roles o repara cuentas desconocidas. Si falla, coordina la revisión; no borres la cuenta
  ni cambies credenciales compartidas para probar. Este comando **modifica la base local** al crear
  una cuenta, y necesita la contraseña root solo dentro del servicio MySQL de ese proyecto.
- `task etl:build` construye primero la base T05 desde su lock y después T06; ambas son locales,
  sin push de imágenes ni build contexts nombrados. Usa este comando antes de construir ETL
  directamente con Compose en una máquina nueva. El servicio `publisher` y el comando `etl:publish`
  son los integrados por Juan Carlos en #23; `etl` conserva el diagnóstico T05.
  `.dockerignore` limita el contexto raíz a código
  y contrato: excluye datos, credenciales, entornos y artefactos.
- `task output:prepare` crea la raíz desde el host si falta y prueba operaciones temporales de
  crear/escribir/renombrar/borrar **como UID/GID 10001**, también en `generaciones/` si existe.
  Si la salida ya es accesible, la reutiliza sin cambiar propietarios ni modos. Si no lo es,
  usa root **solo para inicializar una raíz vacía** como 10001:10001, modo 0700, y repite la prueba.
  Si hay datos inaccesibles, falla sin cambiarlos: no usa `chmod 777` ni hace chown recursivo.
  La inicialización de una carpeta vacía cambia su propietario/modo; no se ejecuta sobre carpetas
  ajenas o de uso general. La publicación y el dashboard siguen siendo procesos sin root.
- ETL recibe exclusivamente sus credenciales de lectura y usa `MYSQL_HOST=mysql`, puerto interno
  3306 y timeout inicial 120 s. Dashboard no recibe credenciales y monta `/app/output` en solo lectura.
  No se cambian columnas, consultas, indicadores ni reglas de T01.
- Abre `http://localhost:8501`; `DASHBOARD_HOST_PORT` permite otro puerto. Cambiar un filtro mantiene
  fijada la generación de esa sesión; cuando se publique otra, el botón de la pantalla permite
  cambiar a ella. Un fallo de ETL conserva la última generación válida.
- No se eliminan automáticamente bloqueos abandonados. Recuperación requiere confirmar que no hay
  escritores activos, revisar la última generación y acordar la operación específica. No retirar
  bloqueos por antigüedad ni borrar generaciones que un lector pueda seguir usando.

### Aislamiento de una revisión

`OLIST_ENV_FILE` permite elegir un archivo privado diferente de `.env`; exportarlo al entorno antes
de ejecutar Task (PowerShell: `$env:OLIST_ENV_FILE = "ruta/al/archivo"`) o pasar
`task config OLIST_ENV_FILE="ruta/al/archivo"`. Task y Compose usan la misma
fuente. `OLIST_DATA_ROOT` permite una carpeta con `DATASET`, `SHA256SUMS` y `raw/`; `OLIST_OUTPUT_DIR`,
una salida exclusiva. Si no se indican, se conservan `./data` y `./output`. Un `COMPOSE_PROJECT_NAME`
único y puertos libres aíslan servicios, red y volumen. No basta copiar el código Git para probar
el recorrido real: hacen falta los nueve originales verificados y almacenamiento local suficiente.

Arnés reproducible y evidencia: [T10](verification/T10.md). Crea únicamente sus recursos UUID,
no usa el proyecto global del equipo. Las pruebas Mac/Docker Desktop no acreditan Windows,
Linux nativo, NFS/SMB ni durabilidad tras corte eléctrico.

### Migrar desde #23 sin borrar una salida existente

1. **Edita solo tu archivo privado:** conserva las contraseñas root/importador que ya usa tu
   volumen y añade `MYSQL_ETL_USER=olist_reader` y una nueva `MYSQL_ETL_PASSWORD` de al menos
   32 caracteres permitidos, distinta de las anteriores. No copies `.env.example` encima de tu
   archivo ni restablezcas usuarios existentes. Las órdenes de inspección/parada de Compose
   siguen admitiendo un archivo antiguo sin esos dos campos; publicar exige configurarlos.
2. **Validación local:** `task env:check` detecta valores de ejemplo antes de descargar una imagen.
   Con campos configurados, usa un contenedor para el resto de comprobaciones, sin conectar a MySQL.
3. **Publica en tu entorno local:** `task etl:publish` puede crear la cuenta lectora y una generación
   nueva. Primero comprueba acceso real como 10001; conserva la salida anterior si ya es accesible.
   No cambia permisos de generaciones, elimina bloqueos ni repara carpetas con datos.
4. **Si la salida antigua no es accesible:** no la muevas, borres ni cambies sus permisos mientras
   pueda haber lectores/escritores. Como alternativa sin tocarla, elige una **carpeta nueva**:
   Mac/Linux `export OLIST_OUTPUT_DIR="./output-t10"`; PowerShell
   `$env:OLIST_OUTPUT_DIR = "./output-t10"`. Después `task etl:publish` y, solo si publica correctamente,
   `task dashboard:up`. Ambos usan esa carpeta. Esto crea nueva salida y reconfigura el dashboard
   local; la salida antigua queda intacta. Para volver a ella hay que verificar antes que sigue
   siendo válida y accesible, seleccionar su ruta y acordar el reinicio; no se promete recuperación
   automática ni se elimina la copia anterior.

En **Linux nativo**, inicializar una carpeta vacía a 10001:10001/0700 puede impedir que el usuario
del host la liste o borre sin privilegios, aunque se cree inicialmente desde el host. Es una
consecuencia explícita del aislamiento: no se recomienda un `sudo` o cambio recursivo como arreglo.
Revisar el almacenamiento y acordar su administración antes de usarlo con datos reales. Las pruebas
sobre volumen Linux de Docker comprueban permisos POSIX dentro de su VM, no una instalación completa
en un host Linux nativo. Windows requiere su repetición específica de montajes y comandos.

## Parar vs. destruir
| Acción | Comando | Datos |
|---|---|---|
| Parar | `task db:stop` / `docker compose stop` | **Se conservan** en el volumen `olist_mysql_data` |
| Reiniciar | `docker compose restart mysql` | Se conservan; no se reimporta |
| **Destruir** | `task db:destroy` / `docker compose down -v` | **Se borran** el volumen y todas las tablas. Pide confirmación. |

`docker compose down` sin `-v` elimina los contenedores pero conserva el volumen.

## Reimportar a propósito
El importador nunca borra. Para cargar una versión nueva del dataset:
- **Opción A (base local desechable):** `task db:destroy`, después `task db:up` y `task db:import`.
- **Opción B (conservar el volumen):** borrad a mano las 9 tablas de `olist` desde un cliente MySQL
  y ejecutad `task db:import`.

Usad siempre vuestro propio volumen local, nunca el de otro compañero.

## Problemas frecuentes
- **El puerto 3306 está ocupado:** cambiad `MYSQL_HOST_PORT` en `.env`.
- **`hash mismatch`:** el fichero no es el publicado. Volved a ejecutar `task data:fetch`; si
  persiste, avisad al responsable de T03.
- **MySQL `unhealthy` y `Access denied` en `docker inspect`:** el healthcheck hace un `SELECT 1` con
  el usuario y la contraseña de `.env`, así que falla si `.env` cambió después de crear el volumen
  (las credenciales se fijan en el primer arranque). Restaurad el `.env` anterior o destruid el volumen.
