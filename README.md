# caro-dav-jc-prj-data-automation

Proyecto educativo **MySQL → ETL Python → tres CSV → Streamlit**, a partir de
[Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce).

## Inicio rápido
Necesitáis Docker con Compose v2 y [Task](https://taskfile.dev). La guía completa para Mac y Windows
está en [docs/setup-docker.md](docs/setup-docker.md).

```bash
task demo         # todo de una vez: .env, dataset, MySQL, importación, recuentos y consultas

# o paso a paso:
task setup        # crea .env (sin sobrescribir) y descarga el dataset verificado
                  # edita las contraseñas de .env antes del primer arranque
task db:up        # arranca MySQL y espera a que esté healthy
task db:import    # importa las 9 tablas (se niega si ya existen)
task db:counts    # recuentos por tabla y pedidos por estado
task queries:check  # comprueba las tres consultas SQL contra el origen
task --list       # todos los comandos
```

## T01 · Contrato inicial de datos

- [Especificación autorizada](openspec/changes/define-initial-data-contract/specs/olist-data/spec.md):
  columnas, claves, cinco indicadores, cuatro gráficos, filtros y reglas de calidad.
- [Manual de comprobación](docs/verification/T01.md): revisión documental, ejemplos ejecutables
  sin Docker y reproducción opcional del perfilado de los nueve CSV reales.
- [Evidencia del origen](docs/evidence/T01-source-profile.md): hallazgos observados y límites.
- [Propuesta y estado de revisión](openspec/changes/define-initial-data-contract/proposal.md).

### Grano e indicadores

- `pedidos.csv`: una fila por pedido entregado.
- `articulos.csv`: una fila por artículo dentro de un pedido entregado.
- `pagos.csv`: una fila por registro de pago de un pedido entregado.

Los cinco indicadores son **pedidos entregados**, **clientes compradores**, **porcentaje de
clientes con compra repetida**, **importe registrado en pagos (BRL)** y **porcentaje de entregas
con retraso**. Todos responden al periodo de compra y al estado del cliente seleccionados.
Las fórmulas, denominadores y reglas de cobertura se mantienen únicamente en la
[especificación autorizada](openspec/changes/define-initial-data-contract/specs/olist-data/spec.md#requirement-kpi-definitions).

Comprobación de los ejemplos (Python 3.10+; en Windows puede usarse `py -3`):

```bash
python3 -B docs/verification/check_t01_examples.py
```

Esta entrega **especifica el comportamiento futuro** y comprueba ejemplos y datos de origen.
No implementa ni verifica todavía la ETL, MySQL o Streamlit. No ejecutar comandos de despliegue
que no existan en esta rama. OpenSpec y la estructura común de herramientas pertenecen a T02.

## Documentación
- [docs/setup-docker.md](docs/setup-docker.md): instalación, parar vs. destruir y reimportación.
- [docs/data-provenance.md](docs/data-provenance.md): origen, licencia, hashes, recuentos reales y
  particularidades.
- [docs/agents/](docs/agents/README.md): acuerdos del equipo y guía para agentes.
- [docs/verification/](docs/verification/): evidencias de verificación por tarea.

## Dataset y licencia
Brazilian E-Commerce Public Dataset by **Olist**
([Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)), con licencia
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
Los CSV no están en Git. Se descargan de la release `data-v1` de este repo y se verifican contra
[data/SHA256SUMS](data/SHA256SUMS).

## Cambios por PR
Cada PR añade aquí una entrada con lo que aporta y cómo probarlo
(véase [docs/agents/workflow.md](docs/agents/workflow.md)).

- **T01 (#1): Contrato inicial de datos.** Especificación OpenSpec de los tres CSV, los cinco
  indicadores, los gráficos y los filtros, con ejemplos comprobables. Detalle en la sección T01.
- **T03 (#3): Docker Compose + importación Olist en MySQL**
  - MySQL 8.4.13 con healthcheck, volumen persistente y puerto solo en localhost.
  - El dataset se distribuye como release del repo con verificación SHA-256.
  - Importación segura de las 9 tablas: staging, validación de recuentos y `RENAME` atómico; se niega
    a reimportar sobre tablas existentes.
  - Comandos con Task; `task demo` hace el recorrido completo. Pruebas: `task lint` y `task test`.
  - `AGENTS.md` raíz mínimo, que enlaza la especificación de T01 y `docs/agents/` (T02 puede ampliarlo).
  - Evidencias en [docs/verification/T03.md](docs/verification/T03.md).
- **T04 (#4): tres consultas SQL con claves únicas y conciliación**
  - [queries/](queries/README.md): `pedidos.sql`, `articulos.sql` y `pagos.sql`, solo con pedidos
    `delivered`, una fila por clave de T01 y sin unir artículos con pagos. La ETL los lee tal cual.
  - `task queries:show Q=pedidos` muestra una consulta. `task queries:check` bloquea si hay claves
    repetidas, huérfanos o diferencias con el origen (conciliación exacta), e informa de los avisos
    del origen. `task demo` lo ejecuta al final.
  - Evidencias en [docs/verification/T04.md](docs/verification/T04.md).

## Equipo y atribución

Juan Carlos ([@jcxk](https://github.com/jcxk)), Carolay
([@carovasq](https://github.com/carovasq)) y David Lafuente
([@davidlafuentem](https://github.com/davidlafuentem)). Documentación de T01 preparada por
David Lafuente con asistencia de OpenCode; revisión de los compañeros pendiente.
Infraestructura y dataset de T03 y consultas de T04 preparados por Juan Carlos con asistencia de
Claude Code.
Datos originales: Olist, [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
Enunciado: [Factoria F5 Madrid](https://github.com/Factoria-F5-madrid/IA-project-data-automation).
