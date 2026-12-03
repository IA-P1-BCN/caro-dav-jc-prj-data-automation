# T05 · Extracción en memoria

David Lafuente (@davidlafuentem), con asistencia de OpenCode.

## Alcance y fuentes
T05 prepara ejecución y pruebas; no es todavía una ETL completa. Las reglas de datos se definen
en [T01](../openspec/changes/define-initial-data-contract/specs/olist-data/spec.md). Las consultas
pertenecen a T04: se leen directamente, no se reescriben aquí. T06 validará y publicará salidas.

- `main.py`: diagnóstico; solo imprime recuentos y `extracted_not_validated`/`published: false`.
- `src/extraction.py`: configuración, carga de SQL y extracción; devuelve `Table(columns, rows)`
  por conjunto. Conserva `Decimal`, `datetime`, texto y `None`, sin convertir dinero a float.
- `requirements.lock`: versión y hashes del único paquete de ejecución, sin extras ni
  dependencias transitivas predeterminadas. Metadatos de PyPI revisados; sin auditoría de
  seguridad exhaustiva ni equivalencia binaria entre plataformas. Revisar licencia GPLv2 con
  excepción FOSS del conector antes de una redistribución distinta al contexto educativo.
- `Dockerfile`: Python 3.12.12 fijado por digest; usuario sin privilegios. No incluye `.env`,
  pruebas, datos ni consultas dentro de la imagen: estas se montan desde su fuente autorizada.
- `tests/test_extraction.py`: pruebas con biblioteca estándar, controlador simulado, sin base.
- `tests/integration_mysql.py`: integración con MySQL real **temporal y ficticio**, no Olist.

No se cargan `.env` automáticamente ni se escriben CSV. Todas las tablas quedan en memoria;
`fetchmany` evita un fetch único, pero no hace el consumo total de memoria constante. Esta
decisión se revisará en T06 si el volumen supera el presupuesto disponible.

## Configuración
Solo mediante variables de entorno, nunca contraseñas en argumentos:

| Variable | Uso |
|---|---|
| `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD` | Obligatorias; no se muestran |
| `MYSQL_HOST` | `mysql` por defecto dentro de Compose; localhost solo en una prueba aislada explícita |
| `MYSQL_PORT` | Puerto interno, 3306 por defecto; no confundir con `MYSQL_HOST_PORT` del host |
| `ETL_TIMEOUT_SECONDS` | 10 por defecto, de 1 a 300; espera de conexión/lectura/escritura del driver |

No hay reintentos automáticos. Los timeouts no son un límite total de duración de la ejecución.
Una única transacción `REPEATABLE READ`, snapshot consistente y `READ ONLY` cubre las consultas
InnoDB de T03; no garantiza coherencia si alguien modifica el esquema durante la extracción.
Se hace rollback y cierre incluso tras éxito. Usar cuentas con permiso SELECT; la transacción
de lectura y la comprobación de forma del SELECT no son un sandbox para SQL malicioso.
No enviar esta configuración por redes externas sin acordar TLS y credenciales limitadas.

## Comandos locales de T05
Desde la raíz, con comandos propios mientras se coordina su incorporación al tooling común:

```bash
task --dir etl test PYTHON=python3
task --dir etl build
task --dir etl smoke PYTHON=python3
task --dir etl integration PYTHON=python3
```

Para el primer comando y smoke, `PYTHON` debe apuntar a Python 3.12 (en Windows puede ser
`PYTHON="py -3.12"`). Las pruebas no necesitan instalar el conector en el ordenador. No se
crea ni reutiliza `.venv` de otra sesión. Build descarga imágenes/paquetes y conserva caché e
imagen locales; smoke usa contenedores temporales sin red y sin volúmenes de datos.
La integración crea una red interna y MySQL exclusivo con datos ficticios; elimina solo sus
contenedores/red al terminar y conserva informes bajo `.artifacts/t05-integration/`.

## Acuerdo de dependencias y controles con T02

- **Conector de ejecución:** `etl/requirements.lock` es la única definición mantenida de
  versión y hashes; Dockerfile lo instala con `--require-hashes`. No se copia ese pin al
  perfil dev/EDA ni se instala el conector en el ordenador para ejecutar estas pruebas.
- **Entorno de host:** `task python:setup` usa el lock dev de T02 en la `.venv` de esta carpeta.
  Sus 125 pruebas actuales incluyen las 20 unitarias ETL; `task python:lint` incluye `etl/`.
  Las unitarias simulan el conector. Los scripts de Docker solo necesitan biblioteca estándar
  para organizar pruebas: la conexión real la hace Python dentro de la imagen ETL.
- `task python:test` no arranca bases ni contenedores. El MySQL de integración solo se crea
  mediante el comando explícito `task --dir etl integration`.
- CI preparada: unitarias compartidas en Linux/Windows y job ETL Docker en Linux para build,
  unitarias dentro de la imagen, errores aislados y MySQL ficticio. No se publica la imagen,
  no se usan secretos/datos del equipo ni se afirma CI remota ejecutada antes de publicarla.

## Integración pendiente, no ejecutar todavía sobre MySQL compartido
El servicio `etl` existente ya usa `build: ./etl`, pero no monta `queries/`: antes de considerar
T05 entregada hay que acordar con Juan Carlos su montaje de solo lectura en `/app/queries` y
verificar con los archivos exactos de T04. No se ha modificado Compose unilateralmente.
Hasta entonces, con configuración válida la ejecución normal informa de que no puede leer
las consultas y pide comprobar ruta/montaje. T04 ya está integrado; el SQL no falta en Git.

T02 ya está integrado desde main y mantiene entorno común, CI y bitácora. Esta rama extiende
sus controles con los de T05; no los sustituye ni duplica. La configuración de CI aún no está
publicada/verificada en remoto para T05.
No requiere despliegue ni entrega automática de artefactos: es un proceso local educativo.

Ver [manual y evidencia T05](../docs/verification/T05.md) y
[OpenSpec](../openspec/changes/prepare-etl-extraction/proposal.md).

## Prueba anticipada de integración
`tests/integration_mysql.py --project <copia-integrada>` requiere una copia aislada con T02,
T04 y T05 ya reunidas. No reúne ramas ni modifica Compose por sí mismo. Construye una imagen
ETL local, crea una red Docker interna y un MySQL exclusivo con almacenamiento temporal en RAM,
sin puertos publicados, y carga los esquemas T03 y `tests/fixtures/mysql-seed.sql` (ficticio).
Ejecuta el comprobador original T04 y `tests/probe_mysql.py` sobre sus consultas exactas.
La fixture SQL se redactó independientemente de los resultados esperados de `results.json`;
ambas representaciones son evidencia de prueba y su igualdad se comprueba, no dos fuentes de
transformaciones productivas.

La prueba verifica tipos nativos, filtros, repetición, lectura consistente con una escritura
concurrente, imposibilidad de escribir en la transacción de lectura, error SQL y selección
vacía. Las únicas escrituras son en la base ficticia creada por el script. Se eliminan su
contenedor y red al terminar; imagen, caché y logs redactados quedan locales. No usa Olist,
`.env` del equipo, bases compartidas, conexiones externas de base de datos o publicación CSV.
No sustituye la repetición sobre la base actualizada de `main` ni prueba el servicio Compose definitivo.
