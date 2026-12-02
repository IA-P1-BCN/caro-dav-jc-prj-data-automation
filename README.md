# caro-dav-jc-prj-data-automation

Automatización **MySQL → ETL en Python → CSV → dashboard en Streamlit** sobre el dataset público de
Olist (99.441 pedidos, 2016–2018). El enunciado está en
[Factoria-F5-madrid/IA-project-data-automation](https://github.com/Factoria-F5-madrid/IA-project-data-automation).

Equipo: Juan Carlos ([@jcxk](https://github.com/jcxk)), Carolay ([@carovasq](https://github.com/carovasq))
y David ([@davidlafuentem](https://github.com/davidlafuentem)).

## Inicio rápido
Necesitáis Docker con Compose v2 y [Task](https://taskfile.dev). La guía completa para Mac y Windows
está en [docs/setup-docker.md](docs/setup-docker.md).

```bash
task demo         # todo de una vez: .env, dataset, MySQL, importación y recuentos (repetible)

# o paso a paso:
task setup        # crea .env (sin sobrescribir) y descarga el dataset verificado
                  # edita las contraseñas de .env antes del primer arranque
task db:up        # arranca MySQL y espera a que esté healthy
task db:import    # importa las 9 tablas (se niega si ya existen)
task db:counts    # recuentos por tabla y pedidos por estado
task --list       # todos los comandos
```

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

- **T03 (#3): Docker Compose + importación Olist en MySQL**
  - MySQL 8.4.13 con healthcheck, volumen persistente y puerto solo en localhost.
  - El dataset se distribuye como release del repo con verificación SHA-256.
  - Importación segura de las 9 tablas: staging, validación de recuentos y `RENAME` atómico; se niega
    a reimportar sobre tablas existentes.
  - Comandos con Task; `task demo` hace el recorrido completo. Pruebas: `task lint` y `task test`.
  - Evidencias en [docs/verification/T03.md](docs/verification/T03.md).
