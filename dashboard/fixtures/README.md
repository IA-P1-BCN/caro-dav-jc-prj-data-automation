# Fixtures del dashboard

Datos **ficticios**. No son Olist. Sirven para desarrollar el dashboard sin
depender del ETL (issue #7 / T07: "Usar fixtures ficticias según T01,
identificadas como demostración").

Las tres tablas llevan todas las columnas obligatorias del contrato, en su
orden, incluidas `order_status` (siempre `delivered`) y `payment_installments`.
Las cuotas son todas distintas de cero a propósito: el aviso de cuotas cero se
prueba construyendo el caso en el test, para que la base siga sin advertencias.

Cada fila existe para poner a prueba una regla del contrato (#1):

| Caso | Dónde | Qué comprueba |
| :--- | :--- | :--- |
| P1 con pedidos en enero y junio | `O01`, `O02` | el % que repite cuenta pedidos **dentro de la selección**, no el historial |
| P3 con dos pedidos en febrero | `O04`, `O05` | repetición dentro del mismo mes |
| Pedido con 2 artículos y 2 pagos | `O01` | el importe de pagos se cuenta **una vez** (165,00), no cuatro |
| Entrega el mismo día estimado, a las 23:50 | `O08` | comparar **días naturales**: no es retraso |
| Sin fecha de entrega | `O07` | sale del cálculo de retraso y se cuenta como excluido |
| Sin categoría original ni traducción | `O05` | no desaparece: se agrupa aparte y se etiqueta «Sin categoría» |
| Categoría original sin traducción | `O08`, `pc_gamer` | se agrupa por el portugués y se etiqueta con él; **no** se funde con la anterior |
| Tres estados de cliente | SP, RJ, MG | el filtro de estado tiene algo que filtrar |

## Totales calculados a mano

Para la selección completa (todas las fechas, todos los estados):

| Magnitud | Valor |
| :--- | ---: |
| Pedidos | 10 |
| Personas distintas | 8 |
| Personas con 2+ pedidos | 2 de 8 = 25,00 % |
| Importe en pagos | 1.463,00 BRL |
| Importe de productos (sin flete) | 1.330,00 BRL |
| Flete | 133,00 BRL |
| Entregas tardías | 3 de 9 = 33,33 % (1 excluida) |

Las tardías son `O03`, `O05` y `O09`. `O08` no cuenta.

## Importe de productos por categoría

Se agrupa por la categoría **original**, y la etiqueta es la traducción
cuando existe. `pc_gamer` es una categoría real de Olist sin traducir.

| Categoría original | Etiqueta | Importe |
| :--- | :--- | ---: |
| `esporte_lazer` | sports_leisure | 390,00 |
| `relogios_presentes` | watches_gifts | 280,00 |
| `cama_mesa_banho` | bed_bath_table | 260,00 |
| `informatica_acessorios` | computers_accessories | 150,00 |
| `pc_gamer` | pc_gamer | 120,00 |
| `beleza_saude` | health_beauty | 70,00 |
| *(vacía)* | Sin categoría | 60,00 |

Suman 1.330,00, igual que el total de productos. Si se agrupara por la
etiqueta traducida, `pc_gamer` y la categoría vacía caerían en el mismo
grupo y sumarían 180,00: dos cosas distintas en una sola barra.

**La trampa del grano, con números:** si se unen `articulos` y `pagos` por
`order_id`, el pedido `O01` pasa de 1 a 4 filas y su importe de 165,00 a
330,00. El total sube de 1.463,00 a 1.628,00 — un 11,3 % inflado. Con Olist
real el enunciado estima un 26 %.
