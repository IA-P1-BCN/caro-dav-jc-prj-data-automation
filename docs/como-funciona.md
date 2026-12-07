# Cómo funciona este proyecto, por dentro

> **Esta guía explica; no define.** Las columnas, las claves, los indicadores, los filtros y las
> reglas de calidad están definidos solo en la
> [especificación T01](../openspec/changes/define-initial-data-contract/specs/olist-data/spec.md).
> Las cifras proceden de las [verificaciones](verification/). Si algo de aquí no coincide con
> ellas, mandan esos documentos. Todas las cifras son del dataset `data-v1`.

Para arrancarlo basta el [inicio rápido del README](../README.md#inicio-rápido). Aquí se cuenta
**qué pasa por dentro y por qué está hecho así**: las ideas que merece la pena llevarse.

## Índice

1. [En 30 segundos](#1-en-30-segundos)
2. [Qué pasa al ejecutar `task demo`](#2-qué-pasa-al-ejecutar-task-demo)
3. [Etapa 1: un origen reproducible](#3-etapa-1-un-origen-reproducible)
4. [Etapa 2: las consultas y la regla de grano](#4-etapa-2-las-consultas-y-la-regla-de-grano)
5. [Bloquear o avisar](#5-bloquear-o-avisar)
6. [Conciliar contra el origen](#6-conciliar-contra-el-origen)
7. [Etapa 3: publicar todo o nada](#7-etapa-3-publicar-todo-o-nada)
8. [Dinero exacto](#8-dinero-exacto)
9. [Etapa 4: el dashboard](#9-etapa-4-el-dashboard)
10. [Mínimo privilegio](#10-mínimo-privilegio)
11. [Cómo sabemos que es correcto](#11-cómo-sabemos-que-es-correcto)
12. [Errores típicos que este proyecto evita](#12-errores-típicos-que-este-proyecto-evita)
13. [Glosario](#13-glosario)

---

## 1. En 30 segundos

**El problema:** Olist, un marketplace brasileño, publica sus ventas en 9 CSV sueltos. Con ellos
no se responde directamente a preguntas como «¿cuánto se ha cobrado?» o «¿cuántas entregas
llegan tarde?».

**La solución:** una cadena automática de cuatro etapas. Cada una deja algo comprobable a la
siguiente, y un solo comando la ejecuta entera.

```mermaid
flowchart LR
    A["📦 9 CSV de Olist<br/>release data-v1"] -->|"① descargar,<br/>verificar e importar"| B[("🐬 MySQL<br/>9 tablas")]
    B -->|"② el ETL ejecuta<br/>3 consultas SQL"| C["🐍 ETL en Python"]
    C -->|"③ validar y<br/>publicar"| D["📄 pedidos.csv<br/>articulos.csv<br/>pagos.csv"]
    D -->|"④ leer"| E["📊 Dashboard<br/>Streamlit"]
```

| Etapa | Qué hace | Comando | Tarea |
|---|---|---|---|
| ① Origen | Descarga los CSV, comprueba sus huellas e importa las 9 tablas | `task data:fetch`, `task db:import` | T03 |
| ② Consultas | Saca pedidos, artículos y pagos de los pedidos entregados y comprueba que cuadran | `task queries:check` | T04 |
| ③ ETL | Lee las consultas en una foto fija de la base, valida y publica los tres CSV juntos | `task etl:publish` | T05, T06 |
| ④ Dashboard | Muestra 5 indicadores y 4 gráficos con filtros | `task dashboard:up` | T07, T08 |

---

## 2. Qué pasa al ejecutar `task demo`

Son los 9 pasos de [Taskfile.yml](../Taskfile.yml#L25-L33), en este orden. Si uno falla, se
para y no sigue.

```mermaid
sequenceDiagram
    actor Tú
    participant T as task demo
    participant M as MySQL
    participant E as ETL
    participant D as Dashboard
    Tú->>T: task demo
    Note over T: 1 env:copy: crea .env<br/>2 env:check: valida claves<br/>3 data:fetch: baja y verifica CSV
    T->>M: 4 db:up: arranca y espera a que esté sano
    T->>M: 5 importa las 9 tablas, o se salta si ya están
    T->>M: 6 db:counts: filas por tabla
    T->>M: 7 queries:check: bloqueos y conciliación
    T->>E: 8 etl:publish
    E->>M: lee en una sola transacción
    Note over E: valida y<br/>publica
    T->>D: 9 dashboard:up
    D-->>Tú: listo en el puerto 8501
```

Se puede repetir sin miedo: no duplica filas en MySQL y cada repetición publica una generación
nueva, conservando las anteriores.

---

## 3. Etapa 1: un origen reproducible

**Idea clave:** si dos personas trabajan con datos distintos, ninguna cifra se puede comparar.
Por eso los datos no se descargan «de Kaggle, como sea», sino de una release fija del repo, y se
comprueban antes de usarlos.

```mermaid
flowchart TD
    R["Release data-v1<br/>en GitHub"] --> F["task data:fetch"]
    F --> H{"¿La huella SHA-256<br/>de cada CSV coincide con<br/>data/SHA256SUMS?"}
    H -- no --> X["❌ Se para:<br/>datos no verificados"]
    H -- sí --> I{"Importación:<br/>¿ya están<br/>las 9 tablas?"}
    I -- "sí, en task demo" --> S["⏭️ Se salta la importación"]
    I -- "a medias, o task db:import<br/>con tablas ya creadas" --> N["❌ Se niega:<br/>nada se mezcla ni se borra"]
    I -- "no hay ninguna" --> OK["✅ Importa las 9 tablas"]
```

- La importación nunca borra ni sobrescribe datos. Una base a medias se rechaza en vez de
  «completarla» ([scripts/import-olist.sh](../scripts/import-olist.sh)).
- Los CSV originales no se suben a Git: se descargan y se verifican.
- Resultado: `orders` tiene 99.441 filas, `order_items` 112.650 y `geolocation` 1.000.163
  ([T03.md:37-44](verification/T03.md#L37-L44)).

---

## 4. Etapa 2: las consultas y la regla de grano

### Población: solo pedidos entregados

De los 99.441 pedidos, **96.478** están `delivered` ([T03.md:37](verification/T03.md#L37)). Todo
el análisis parte de ellos. Los demás estados siguen en MySQL; simplemente no forman parte de lo
que se mide ([regla en T01](../openspec/changes/define-initial-data-contract/specs/olist-data/spec.md#requirement-population-and-source-preservation)).

### Tres consultas, tres «granos»

El **grano** es qué representa una fila. Cada consulta tiene el suyo y una clave que no se
repite ([queries/README.md](../queries/README.md)):

```mermaid
erDiagram
    PEDIDO ||--|{ ARTICULO : "contiene 1 o más"
    PEDIDO ||--o{ PAGO : "se paga con 0 o más"
    PEDIDO {
        string order_id "una fila por pedido"
    }
    ARTICULO {
        string order_id
        int order_item_id "una fila por artículo"
        decimal price
        decimal freight_value
    }
    PAGO {
        string order_id
        int payment_sequential "una fila por pago"
        decimal payment_value
    }
```

| Consulta | Una fila por | Filas |
|---|---|---:|
| [pedidos.sql](../queries/pedidos.sql) | pedido | 96.478 |
| [articulos.sql](../queries/articulos.sql) | artículo de un pedido | 110.197 |
| [pagos.sql](../queries/pagos.sql) | pago de un pedido | 100.756 |

Fuente de las filas: [T04.md:38-46](verification/T04.md#L38-L46).

### La regla de grano: el error más fácil de cometer

**Artículos y pagos no se unen entre sí.** Un pedido con 2 artículos y 2 pagos, unido
directamente por `order_id`, da 2 × 2 = 4 filas, y cada importe aparece dos veces.

Ejemplo con el pedido ficticio `o1`, el de la
[especificación](../openspec/changes/define-initial-data-contract/specs/olist-data/spec.md#requirement-referential-integrity-and-safe-joins)
y [T10.md:176-177](verification/T10.md#L176-L177):

```mermaid
flowchart TB
    subgraph bien["✅ Bien: cada tabla por separado"]
        direction LR
        A1["2 artículos<br/>precio 10,00 + 20,00<br/>flete 1,00 + 2,00"] --> SA["productos = 30,00<br/>flete = 3,00"]
        P1["2 pagos<br/>13,00 + 20,00"] --> SP["pagos = 33,00 ✅"]
    end
    subgraph mal["❌ Mal: unir artículos con pagos por order_id"]
        direction LR
        J["2 artículos × 2 pagos<br/>= 4 filas"] --> SM["pagos = 66,00<br/>¡el doble!"]
    end
    bien ~~~ mal
```

Si hace falta una tabla por pedido, primero se agrega cada tabla a una fila por pedido y después
se unen. En este proyecto ninguna consulta une artículos con pagos.

---

## 5. Bloquear o avisar

No todos los problemas son iguales. La idea es distinguir **un error nuestro**, que impide
publicar, de **una limitación del dataset original**, que se respeta y se anota.

```mermaid
flowchart TD
    P["Problema detectado"] --> Q{"¿Rompe la estructura<br/>o las cuentas?"}
    Q -- "sí: clave repetida, pedido<br/>huérfano, estado distinto…" --> B["⛔ BLOQUEO<br/>no se publica nada"]
    Q -- "no: dato ausente o raro<br/>en el origen" --> W["⚠️ AVISO<br/>se publica, se cuenta<br/>y se muestra"]
```

Avisos reales del dataset, que se conservan sin borrar ni corregir nada
([T04.md:65-77](verification/T04.md#L65-L77)):

| Aviso | Casos | Qué se hace |
|---|---:|---|
| Artículos sin categoría | 1.537 | Se muestran como «Sin categoría» |
| Artículos con categoría sin traducción al inglés (de 2 categorías) | 22 | Se muestra el nombre original |
| Pedidos cuyo pago no coincide con productos + flete | 569 | Solo se informa: no se fuerza a cuadrar |

Las comprobaciones que bloquean están en [blocking.sql](../queries/checks/blocking.sql), y la
regla completa en
[T01](../openspec/changes/define-initial-data-contract/specs/olist-data/spec.md#requirement-blocking-errors-and-source-warnings).

---

## 6. Conciliar contra el origen

**Conciliar** es calcular la misma cifra por dos caminos independientes y exigir que salgan
iguales. Aquí, uno es la salida de las consultas y el otro, las tablas originales
([reconcile.sql](../queries/checks/reconcile.sql#L35-L42)):

| Concepto | Salida = Origen | Diferencia |
|---|---:|---:|
| Pedidos entregados | 96.478 | 0 |
| Clientes únicos | 93.358 | 0 |
| Artículos | 110.197 | 0 |
| Pagos (registros) | 100.756 | 0 |
| Pedidos con algún pago | 96.477 | 0 |
| Importe de productos | 13.221.498,11 BRL | 0,00 |
| Flete | 2.198.275,64 BRL | 0,00 |
| Importe registrado en pagos | 15.422.461,77 BRL | 0,00 |

Fuente: [T04.md:36-46](verification/T04.md#L36-L46). Son cinco recuentos y tres importes, sin
ninguna tolerancia: una diferencia de un céntimo ya bloquea.

---

## 7. Etapa 3: publicar todo o nada

**Idea clave:** el dashboard nunca debe ver un CSV a medio escribir ni mezclar los de dos
ejecuciones.

1. **Una foto fija.** El ETL lee las tres consultas dentro de una única transacción
   `REPEATABLE READ` de solo lectura: las tres ven la base en el mismo instante
   ([etl/README.md:37](../etl/README.md#L37), [T05](verification/T05.md)).
2. **Se prepara aparte.** Los CSV se escriben en una carpeta temporal, se validan y se les
   calcula la huella.
3. **Se activa de una vez.** La carpeta pasa a `generaciones/<id>/` con su manifiesto, y
   `actual.json` se sustituye en una sola operación. Es el único momento en que cambia lo que ve
   el dashboard: si algo falla antes, `actual.json` sigue apuntando a la generación anterior.
   Puede quedar una carpeta temporal `.preparacion-*` para diagnóstico, que nunca se activa ni se
   borra sola ([T06.md:148-153](verification/T06.md#L148-L153))
   ([docs/development.md](development.md#publicacion-csv),
   [T06](verification/T06.md)).

```mermaid
sequenceDiagram
    participant M as MySQL
    participant E as ETL
    participant O as output/
    participant D as Dashboard
    E->>M: abre transacción de solo lectura
    M-->>E: pedidos, artículos y pagos de la misma foto
    E->>M: bloqueos y conciliación en esa misma foto
    alt bloqueo o conciliación falla
        Note over E,O: ⛔ no se escribe ningún CSV<br/>actual.json no cambia
    else todo cuadra
        E->>O: escribe en .preparacion-*
        alt falla al escribir o validar los CSV
            Note over E,O: ⛔ no se activa nada: actual.json no cambia<br/>.preparacion-* puede quedar para diagnóstico
        else los tres CSV son correctos
            E->>O: mueve a generaciones/id con manifiesto y huellas
            E->>O: sustituye actual.json de una vez
        end
    end
    D->>O: lee actual.json
    D->>O: comprueba huellas y totales del manifiesto
    Note over D: calcula solo<br/>si todo coincide
```

```text
output/
├── actual.json            ← {"generacion": "<id>"}: cuál es la activa
└── generaciones/
    ├── <id-anterior>/     ← se conserva
    └── <id>/
        ├── pedidos.csv
        ├── articulos.csv
        ├── pagos.csv
        └── _manifiesto.json   ← huellas, filas y totales
```

---

## 8. Dinero exacto

En `float`, `0.1 + 0.2` vale `0.30000000000000004`. Con millones de importes, esos errores se
acumulan y una conciliación al céntimo fallaría.

- En MySQL, el dinero es `DECIMAL(10,2)`.
- En Python se lee como `Decimal`, nunca como `float`
  ([queries/README.md](../queries/README.md#cómo-usarlas), [T08](verification/T08.md)).
- Los porcentajes se calculan exactos y se redondean **una sola vez**, al final, con la mitad
  hacia arriba.

---

## 9. Etapa 4: el dashboard

El dashboard **no se conecta a MySQL**: solo lee la generación publicada, en solo lectura.

### Los cinco indicadores

Las definiciones exactas están en la
[especificación T01](../openspec/changes/define-initial-data-contract/specs/olist-data/spec.md#requirement-kpi-definitions).
Aquí va la idea y la cifra con todos los pedidos entregados
([T10.md:287](verification/T10.md#L287), [T09.md:150-152](verification/T09.md#L150-L152)):

| Indicador | En palabras sencillas | Cifra |
|---|---|---:|
| Pedidos entregados | Cuántos pedidos distintos hay en la selección | 96.478 |
| Clientes compradores | Cuántas personas distintas compraron | 93.358 |
| Clientes con compra repetida | Qué parte de esas personas compró dos veces o más | 3,00 % |
| Importe registrado en pagos | Lo que suman los pagos registrados de esos pedidos | 15.422.461,77 BRL |
| Entregas con retraso | Qué parte de los pedidos con fechas válidas llegó después del día estimado | 6,77 % |

Dos detalles que muestran el cuidado con los datos:
- El **retraso** compara días: entregar el mismo día estimado no es tarde. Los pedidos con fechas
  ausentes o imposibles se apartan de ese cálculo y se cuentan aparte.
- Si no hay datos, se muestra «Sin datos», nunca un 0 % inventado.

### Los cuatro gráficos

| Gráfico | Pregunta que responde |
|---|---|
| Clientes | ¿Cuántas personas compran una vez y cuántas repiten? |
| Geografía | ¿En qué estados viven los clientes que más pagos han registrado, en BRL? |
| Tiempo | ¿Cómo evolucionan los pedidos mes a mes? |
| Vendedores o categorías | ¿Quién vende más? Suma solo el precio de los productos de cada uno |

### Los filtros

- **Fechas:** de compra, con los dos días elegidos incluidos enteros.
- **Estado del cliente:** al empezar están todos marcados. Si se desmarcan todos, la selección
  queda **vacía** (0 pedidos), no «todos».
- Los mismos filtros se aplican a indicadores y gráficos a la vez
  ([T01](../openspec/changes/define-initial-data-contract/specs/olist-data/spec.md#requirement-shared-filters)).

---

## 10. Mínimo privilegio

Cada pieza tiene solo los permisos que necesita ([compose.yaml](../compose.yaml),
[T10](verification/T10.md)):

```mermaid
flowchart LR
    I["Importador<br/>usuario MYSQL_USER"] -->|"crea tablas e inserta"| M[("MySQL")]
    E["ETL / publicador<br/>UID 10001, sin root"] -->|"solo SELECT<br/>cuenta olist_reader"| M
    E -->|"escribe"| O["📁 output/"]
    D["Dashboard<br/>UID 10001, sin root"] -->|"solo lectura"| O
    D -. "sin credenciales" .-x M
```

- La cuenta del ETL solo puede leer (`SELECT`): aunque fallara, no podría modificar la base.
- El ETL, el publicador y el dashboard se ejecutan sin root (UID 10001). El servidor MySQL y el
  importador usan la imagen oficial `mysql:8.4.13`, sin cambio de usuario
  ([compose.yaml:53-55](../compose.yaml#L53-L55)).
- Las contraseñas viven en `.env`, que nunca se sube a Git.

---

## 11. Cómo sabemos que es correcto

Cada tarea dejó una evidencia en [docs/verification/](verification/) que separa lo esperado de
lo observado:

```mermaid
flowchart LR
    T01["T01<br/>contrato"] --> T02["T02<br/>estructura y CI"] --> T03["T03<br/>importación"] --> T04["T04<br/>consultas"] --> T05["T05/T06<br/>ETL"] --> T08["T07/T08<br/>dashboard"]
    T08 --> T09["T09<br/>Windows"]
    T08 --> T10["T10<br/>Mac"]
```

- Los indicadores del dashboard se contrastaron con **SQL independiente**, escrito directamente
  sobre las tablas originales sin pasar por las consultas de T04, en Mac
  ([T10](verification/T10.md)) y en Windows ([T09](verification/T09.md)).
- **Límite de T09:** el recorrido en Windows se hizo con la publicación lanzada a mano, antes de
  la cuenta de solo lectura y de los permisos que añadió T10.

---

## 12. Errores típicos que este proyecto evita

| ❌ Error | ✅ Cómo se evita aquí |
|---|---|
| Unir artículos con pagos y duplicar importes | Cada tabla se agrega por separado (sección 4) |
| Guardar dinero en `float` | `DECIMAL` en MySQL y `Decimal` en Python (sección 8) |
| Publicar un CSV a medias o mezclar ejecuciones | Generaciones y `actual.json` cambiado de una vez (sección 7) |
| Que «sin filtro» y «filtro vacío» signifiquen lo mismo | Desmarcar todo da 0 pedidos (sección 9) |
| Dar a cada programa más permisos de los necesarios | Cuenta de solo lectura y contenedores sin root (sección 10) |
| Trabajar con datos sin verificar | Huellas SHA-256 de una release fija (sección 3) |
| «Arreglar» datos raros a escondidas | Avisos contados y visibles, nada se borra (sección 5) |

---

## 13. Glosario

| Término | Qué significa aquí |
|---|---|
| **Grano** | Qué representa una fila: un pedido, un artículo o un pago |
| **Población** | Los pedidos que se analizan: los entregados (`delivered`) |
| **Conciliación** | Calcular una cifra por dos caminos y exigir diferencia cero |
| **Bloqueo / aviso** | Error que impide publicar / limitación del origen que se anota |
| **Instantánea** | Lectura de la base como estaba en un único instante |
| **Generación** | Un juego completo de los tres CSV de una misma ejecución |
| **Manifiesto** | Ficha de cada generación: huellas, filas y totales |
| **Huella (SHA-256)** | «DNI» de un fichero: si cambia un byte, cambia la huella |
