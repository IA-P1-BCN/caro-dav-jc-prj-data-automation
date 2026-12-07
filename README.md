# caro-dav-jc-prj-data-automation

Proyecto educativo que convierte los datos de ventas de [Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
en un dashboard, de forma automática y reproducible.

> 📘 **¿Quieres entender cómo funciona por dentro?** Lee la guía
> [**Cómo funciona este proyecto**](docs/como-funciona.md): diagramas de cada etapa, la regla de
> grano, la publicación «todo o nada» y los errores típicos que evita.

## Qué hace, paso a paso

```mermaid
flowchart LR
    subgraph S1["① ORIGEN"]
        direction TB
        A["📦 9 CSV Olist<br/>release data-v1"] --> A2{"🔐 huella<br/>SHA-256"}
        A2 -->|ok| B[("🐬 MySQL<br/>9 tablas")]
        A2 -.->|falla| X1["❌ no se carga"]
    end
    subgraph S2["② CONSULTAS"]
        direction TB
        Q["🔎 3 consultas SQL<br/>solo entregados"] --> Q2{"⚖️ bloqueos 0<br/>diferencia 0,00"}
        Q2 -->|ok| Q3["✔️ listas<br/>para el ETL"]
        Q2 -.->|falla| X2["❌ se para"]
    end
    subgraph S3["③ ETL"]
        direction TB
        E["🐍 foto fija<br/>solo SELECT"] --> E2{"✅ valida<br/>los 3 CSV"}
        E2 -->|ok| G["📄 generación<br/>nueva + manifiesto"]
        E2 -.->|falla| X3["❌ no publica<br/>sigue la anterior"]
    end
    subgraph S4["④ DASHBOARD"]
        direction TB
        D["📊 Streamlit<br/>solo lectura"] --> K["5 indicadores<br/>4 gráficos<br/>2 filtros"]
    end
    S1 ==> S2 ==> S3 ==> S4
    classDef stop fill:#fde2e2,stroke:#c0392b,color:#7b241c
    classDef gate fill:#fff4d6,stroke:#b7950b
    class X1,X2,X3 stop
    class A2,Q2,E2 gate
```

Todo el recorrido se lanza con **`task demo`**. Cada etapa tiene una comprobación: si falla, el
proceso **se para** en ese punto y no se publica nada a medias.

| Etapa | Entra → Sale | Qué se comprueba | 🎓 Lo que debes aprender |
|---|---|---|---|
| **① Origen**<br/>`task data:fetch`<br/>`task db:import`<br/>T03 | 9 CSV de la release `data-v1` → **9 tablas** en MySQL (99.441 pedidos) | La huella SHA-256 de cada CSV. Con `task demo`, si las 9 tablas ya están, la importación se salta; si están a medias, se niega | **Reproducibilidad:** todos usan exactamente los mismos datos, y nada se borra ni se mezcla |
| **② Consultas**<br/>`task queries:check`<br/>T04 | 9 tablas → 3 consultas con **solo los pedidos entregados**: 96.478 pedidos, 110.197 artículos, 100.756 pagos | **Bloqueos** (claves repetidas, huérfanos…) deben dar 0. **Conciliación:** los totales coinciden con el origen, diferencia 0,00 BRL | **Grano:** una fila por pedido, por artículo o por pago. Unir artículos con pagos duplica importes (33 BRL → 66 BRL) |
| **③ ETL**<br/>`task etl:publish`<br/>T05–T06 | Consultas → una **generación**: `pedidos.csv`, `articulos.csv` y `pagos.csv` + manifiesto con huellas y totales | Lee en una **foto fija** (una transacción) con una cuenta que solo puede hacer `SELECT`. Valida tipos, claves y totales antes de activar | **Todo o nada:** la generación nueva se activa de una vez; si algo falla, sigue la anterior. El dinero va en `Decimal`, nunca en `float` |
| **④ Dashboard**<br/>`task dashboard:up`<br/>T07–T08 | Generación activa → **5 indicadores, 4 gráficos y 2 filtros** en <http://127.0.0.1:8501> | Antes de calcular, comprueba las huellas y los totales del manifiesto. No se conecta a MySQL | **Mínimo privilegio y honestidad:** sin credenciales, solo lectura; «Sin datos» en vez de un 0 % inventado |

Cifras del dataset `data-v1`, verificadas en [T04](docs/verification/T04.md) y
[T10](docs/verification/T10.md). Cada idea está explicada con diagramas en
[Cómo funciona](docs/como-funciona.md).

## Grano e indicadores

**Grano** = qué representa una fila. Los tres CSV tienen un grano distinto y una clave que no se
repite; por eso artículos y pagos **nunca se unen entre sí** sin agregar antes.

| CSV | Una fila por | Clave | Filas |
|---|---|---|---:|
| `pedidos.csv` | pedido entregado | `order_id` | 96.478 |
| `articulos.csv` | artículo de un pedido | `order_id` + `order_item_id` | 110.197 |
| `pagos.csv` | pago de un pedido | `order_id` + `payment_sequential` | 100.756 |

**Los 5 indicadores** del dashboard, con todos los pedidos entregados. La definición exacta de
cada uno está en la [especificación T01](openspec/changes/define-initial-data-contract/specs/olist-data/spec.md#requirement-kpi-definitions); aquí va la idea:

| Indicador | Qué mide, en palabras sencillas | Cifra |
|---|---|---:|
| Pedidos entregados | Pedidos distintos de la selección | 96.478 |
| Clientes compradores | Personas distintas que compraron | 93.358 |
| Clientes con compra repetida | Qué parte de esas personas compró dos veces o más | 3,00 % |
| Importe registrado en pagos | Suma de los pagos registrados de esos pedidos | 15.422.461,77 BRL |
| Entregas con retraso | Qué parte de los pedidos con fechas válidas llegó después del día estimado | 6,77 % |

Filas: [T04](docs/verification/T04.md); indicadores: [T10](docs/verification/T10.md) y
[T09](docs/verification/T09.md), contrastados con SQL independiente.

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
