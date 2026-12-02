# caro-dav-jc-prj-data-automation

Proyecto educativo **MySQL → ETL Python → tres CSV → Streamlit**, a partir de
[Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce).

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

## Equipo y atribución

Juan Carlos ([@jcxk](https://github.com/jcxk)), Carolay
([@carovasq](https://github.com/carovasq)) y David Lafuente
([@davidlafuentem](https://github.com/davidlafuentem)). Documentación de T01 preparada por
David Lafuente con asistencia de OpenCode; revisión de los compañeros pendiente.
Datos originales: Olist, [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
Enunciado: [Factoria F5 Madrid](https://github.com/Factoria-F5-madrid/IA-project-data-automation).
