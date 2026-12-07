# caro-dav-jc-prj-data-automation

Proyecto educativo que convierte los datos de ventas de [Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
en un dashboard, de forma automática y reproducible.

> 📘 **¿Quieres entender cómo funciona por dentro?** Lee la guía
> [**Cómo funciona este proyecto**](docs/como-funciona.md): diagramas de cada etapa, la regla de
> grano, la publicación «todo o nada» y los errores típicos que evita.

## Qué hace, paso a paso

```mermaid
flowchart LR
    A["📦 Dataset Olist<br/>9 CSV originales"] -->|"① descarga<br/>verificada"| B[("🐬 MySQL<br/>9 tablas")]
    B -->|"② 3 consultas<br/>SQL"| C["🐍 ETL Python"]
    C -->|"③ valida y<br/>publica"| D["📄 pedidos.csv<br/>articulos.csv<br/>pagos.csv"]
    D -->|"④ lee"| E["📊 Dashboard<br/>Streamlit"]
```

| Paso | Qué pasa | Por qué importa |
|---|---|---|
| **① Origen** | Se descargan los 9 CSV de Olist desde una release de este repo, se comprueba su huella SHA-256 y se importan tal cual en MySQL. | Todos trabajamos con los mismos datos, sin tocarlos. |
| **② Consultas** | Tres consultas sacan solo los pedidos **entregados**: una fila por pedido, otra por artículo y otra por pago. | Cada importe se cuenta una vez: artículos y pagos nunca se mezclan. |
| **③ ETL** | Python ejecuta las consultas, valida claves, nulos e importes y publica los tres CSV juntos. | Si algo no cuadra con el origen, no se publica nada. |
| **④ Dashboard** | Streamlit lee la generación de CSV que el ETL tenga activada y muestra 5 indicadores y 4 gráficos, con filtros por fecha y estado del cliente. | Responde preguntas de negocio sin tocar la base de datos. |

Los cuatro bloques están implementados. T10 conecta Compose al publicador validado y al lector real;
su verificación integrada y las limitaciones vigentes están en [T10](docs/verification/T10.md).
En Compose el dashboard exige datos publicados: no sustituye una salida ausente por demostraciones.
Fuera de esa configuración, conserva la demostración ficticia identificada de T07.
La evidencia Windows entregada está en [T09](docs/verification/T09.md): verifica `49bd22f`,
con publicación manual. No acredita todavía los ajustes posteriores de cuenta/permisos de T10.

Las reglas de cada paso (columnas, claves, indicadores) están en la
[especificación](openspec/changes/define-initial-data-contract/specs/olist-data/spec.md).

## Inicio rápido
Necesitas Docker con Compose v2 y [Task](https://taskfile.dev).

```bash
task env:copy    # conserva un archivo privado existente; el ejemplo NO contiene contraseñas utilizables
```

En `.env`, establece tres contraseñas distintas: `MYSQL_ROOT_PASSWORD`, `MYSQL_PASSWORD` y
`MYSQL_ETL_PASSWORD`. La del lector ETL necesita al menos 32 letras/números/guion/guion bajo.
No publiques ese archivo. Después:

```bash
task demo        # datos verificados → importación → controles → publicación → dashboard
task --list      # todos los comandos
```

Abre `http://localhost:8501` (o el puerto configurado). Repetir conserva MySQL y las generaciones
anteriores: no acumula filas, pero publica una generación nueva. Se comprueba la cuenta de lectura
existente sin cambiar su contraseña o ampliar privilegios. Si falla publicación, el comando se
detiene; no activa una preparación parcial ni borra la última salida válida.

El recorrido descarga datos/imágenes y crea recursos Docker locales. No despliega ni publica nada
en Internet. Paso a paso y solución de problemas: [docs/setup-docker.md](docs/setup-docker.md).

## Más información
- [Especificación de datos (T01)](openspec/changes/define-initial-data-contract/specs/olist-data/spec.md)
- [Consultas SQL](queries/README.md) y [dashboard](dashboard/README.md),
  con sus verificaciones [T07](docs/verification/T07.md) y [T08](docs/verification/T08.md)
- [Preparación ETL (T05)](etl/README.md) y [verificación](docs/verification/T05.md)
- [Exploración Olist (T11)](analysis/olist_eda.ipynb) y [reproducción y límites](docs/verification/T11.md)
- [Origen del dataset](docs/data-provenance.md)
- [Recorrido completo con Docker en Windows (T09)](docs/verification/T09.md): el
  camino entero con Olist real, con tiempos y cifras contrastadas con SQL
- [Entorno Python y notebooks](docs/development.md) y [comprobación T02](docs/verification/T02.md)
- [Bitácora](docs/project-log.md) y [estado de automatización](docs/project-automation.md)
- [Acuerdos del equipo](AGENTS.md) y [evidencias de verificación](docs/verification/)
- [Verificación global en Mac (T10)](docs/verification/T10.md): versión,
  comprobaciones ejecutadas y pendientes de aceptación de la entrega.

Equipo: Juan Carlos ([@jcxk](https://github.com/jcxk)), Carolay ([@carovasq](https://github.com/carovasq))
y David Lafuente ([@davidlafuentem](https://github.com/davidlafuentem)).

Documentación T01 y actualización de este README: David Lafuente, con asistencia de OpenCode.
Infraestructura y consultas: Juan Carlos, con asistencia de Claude Code. Contribuciones y revisión en cada PR.

Datos: Olist, [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
Enunciado: [Factoria F5](https://github.com/Factoria-F5-madrid/IA-project-data-automation).
