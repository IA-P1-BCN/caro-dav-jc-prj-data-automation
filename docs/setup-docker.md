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
| 3. Descargar y verificar el dataset | `task data:fetch` | `docker compose --profile tools run --rm --build fetch` |
| 4. Arrancar MySQL (espera a *healthy*) | `task db:up` | `docker compose up -d --wait mysql` |
| 5. Importar las 9 tablas | `task db:import` | `docker compose --profile tools run --rm importer` |
| 6. Ver recuentos (solo lectura) | `task db:counts` | `docker compose --profile tools run --rm --entrypoint bash importer /scripts/db-counts.sh` |
| 7. Comprobar las consultas de T04 (solo lectura) | `task queries:check` | `docker compose --profile tools run --rm --entrypoint bash importer /scripts/queries.sh check` |
| 8. Publicar una generación de los tres CSV (ETL, T06) | `task etl:publish` | `docker build -t olist-etl:t05-local ./etl`, `docker build -t olist-etl:publish --build-arg EXTRACTION_IMAGE=olist-etl:t05-local -f etl/publication/Dockerfile .` y `docker compose --profile etl run --rm publisher` |
| 9. Abrir el dashboard en <http://127.0.0.1:8501> | `task dashboard:up` | `docker compose --profile dashboard up -d --build --wait dashboard` |

- `task demo` hace los pasos 1 y 3–9 de una vez (unos 55 s en un Mac con la base ya importada).
  Cada ejecución publica una generación nueva en `output/generaciones/` y mueve `output/actual.json`
  a ella; las anteriores se conservan. Si una comprobación bloquea, no se publica nada.
- `task dashboard:stop` para el dashboard; MySQL y `output/` se conservan. Se puede repetir: si las 9 tablas ya existen, se
  salta la importación (`SKIP_IF_IMPORTED=1`) en lugar de fallar. Una importación parcial sigue
  rechazándose.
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
