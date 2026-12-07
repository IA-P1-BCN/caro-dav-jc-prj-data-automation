"""Configuración del dashboard — issues #7 y #8 (T07/T08).

Los nombres de columna salen del contrato de datos (T01, #1) y las rutas de
publicación del acuerdo físico de T06 (#6), recogido en
`docs/development.md#publicacion-csv`. Ninguno de los dos se decide aquí: si
uno cambia, se ajusta este archivo y nada más.
"""

from pathlib import Path

RAIZ_DASHBOARD = Path(__file__).resolve().parent

# Fixtures propias para desarrollar sin el ETL. Son datos ficticios y la
# interfaz lo anuncia (criterio de T07: "datos ficticios claramente identificados").
DIRECTORIO_FIXTURES = RAIZ_DASHBOARD / "fixtures"

# Raíz de publicación del ETL. Dentro van el selector y las generaciones,
# no los CSV: el acuerdo de T06 está unas líneas más abajo.
DIRECTORIO_SALIDA = Path("output")

# Variable de entorno para apuntar a otra carpeta sin tocar el código.
VARIABLE_ENTORNO_DATOS = "DASHBOARD_DATA_DIR"

ARCHIVOS = {
    "pedidos": "pedidos.csv",
    "articulos": "articulos.csv",
    "pagos": "pagos.csv",
}

# ---------------------------------------------------------------------------
# Protocolo físico de publicación — T06 (#6), «Acuerdo de publicación y
# lectura de CSV» en docs/development.md. Esto ya no es una propuesta: es lo
# que escribe `etl/publication/store.py`.
#
#   output/
#   ├── actual.json              {"generacion": "<id>"}
#   └── generaciones/
#       └── <id>/
#           ├── pedidos.csv
#           ├── articulos.csv
#           ├── pagos.csv
#           └── _manifiesto.json
#
# Una **generación** es el conjunto de tres CSV validados en una misma
# ejecución. `actual.json` solo dice cuál está activa; no es una prueba de
# validación ni un dato de negocio.
# ---------------------------------------------------------------------------

ARCHIVO_SELECTOR = "actual.json"
DIRECTORIO_GENERACIONES = "generaciones"
ARCHIVO_MANIFIESTO = "_manifiesto.json"

# El mismo identificador que acepta el publicador: minúsculas ASCII, números,
# guion y guion bajo, empezando por letra o número. Ni barras, ni puntos, ni
# rutas: el selector nombra una carpeta dentro de `generaciones/`, y nada más.
PATRON_GENERACION = r"[a-z0-9][a-z0-9_-]{0,127}"

# Versión del manifiesto que este lector sabe interpretar. Si T06 publica otra,
# el dashboard lo dice en vez de leer campos que quizá signifiquen otra cosa.
VERSION_MANIFIESTO = 1

# Los importes que el manifiesto registra, y la columna interna que los suma
# en el dashboard. Sirven para conciliar: si la suma del CSV no coincide con la
# que T06 validó contra el origen, las cifras no se muestran.
TOTALES_MANIFIESTO = {
    "pagos.payment_value": ("pagos", "importe"),
    "articulos.price": ("articulos", "precio"),
    "articulos.freight_value": ("articulos", "flete"),
}

# ---------------------------------------------------------------------------
# Nombres de columna.  Izquierda: nombre interno, estable, usado en todo el
# dashboard.  Derecha: el nombre en el CSV, que fija el contrato de T01.
# ---------------------------------------------------------------------------

# El orden sigue el de las tablas del contrato, para que se puedan comparar
# de un vistazo con `openspec/.../specs/olist-data/spec.md`.
PEDIDOS = {
    "pedido": "order_id",
    "persona": "customer_unique_id",
    "estado_cliente": "customer_state",
    "estado_pedido": "order_status",
    "fecha_compra": "order_purchase_timestamp",
    "fecha_entrega": "order_delivered_customer_date",
    "fecha_estimada": "order_estimated_delivery_date",
}

ARTICULOS = {
    "pedido": "order_id",
    "articulo": "order_item_id",
    "producto": "product_id",
    "vendedor": "seller_id",
    # Las dos categorías son columnas obligatorias del contrato, y no son
    # intercambiables: se AGRUPA por la original y se ETIQUETA con la
    # traducción. «No agrupar por etiqueta traducida», dice el contrato.
    "categoria_original": "product_category_name",
    "categoria_traducida": "product_category_name_english",
    "precio": "price",
    "flete": "freight_value",
}

PAGOS = {
    "pedido": "order_id",
    "secuencia": "payment_sequential",
    "tipo": "payment_type",
    "cuotas": "payment_installments",
    "importe": "payment_value",
}

# El contrato fija el formato: «Fechas SHALL tener formato
# `YYYY-MM-DD HH:MM:SS`, sin inventar zona horaria». Declararlo hace que una
# fecha con otro formato quede como nula y bloquee, en vez de que pandas
# intente adivinarla fila por fila.
FORMATO_FECHA_CSV = "%Y-%m-%d %H:%M:%S"

FECHAS = {
    "pedidos": ["fecha_compra", "fecha_entrega", "fecha_estimada"],
    "articulos": [],
    "pagos": [],
}

CLAVES = {
    "pedidos": ["pedido"],
    "articulos": ["pedido", "articulo"],
    "pagos": ["pedido", "secuencia"],
}

# Columnas que el contrato marca como no nulas. Un campo obligatorio vacío
# bloquea la salida: no es un nulo, es un dato que falta. Y pasa callado si no
# se comprueba — un `customer_unique_id` vacío se cuenta como una persona más
# y cambia el porcentaje de repetición.
#
# Las dos categorías de `articulos` no están aquí: el contrato las declara
# nulables, y un artículo sin categoría se agrupa aparte.
OBLIGATORIAS = {
    "pedidos": ["pedido", "persona", "estado_cliente", "estado_pedido",
                "fecha_compra"],
    "articulos": ["pedido", "articulo", "producto", "vendedor", "precio",
                  "flete"],
    "pagos": ["pedido", "secuencia", "tipo", "cuotas", "importe"],
}

# Columnas numéricas y su regla, tal como las fija el contrato. Se comprueban
# antes de convertirlas, leyendo el texto del CSV: así se detecta un importe
# con tres decimales o con separador de miles, que al convertirlo a número se
# redondearía en silencio y haría desaparecer dinero.
#
#   nombre interno -> (tipo, mínimo permitido, se admite el mínimo)
NUMEROS = {
    "articulos": {
        "articulo": ("entero", 1, True),    # «Mayor que cero»
        "precio": ("dinero", 0, False),     # «Mayor que cero»
        "flete": ("dinero", 0, True),       # «Mayor o igual que cero»
    },
    "pagos": {
        "secuencia": ("entero", 1, True),   # «Mayor que cero»
        "cuotas": ("entero", 0, True),      # «Mayor o igual que cero»
        "importe": ("dinero", 0, True),     # «Mayor o igual que cero»
    },
    "pedidos": {},
}

# Etiquetas y unidades que la interfaz muestra explícitamente (T08).
MONEDA = "BRL"
POBLACION = "delivered"
ETIQUETA_SIN_CATEGORIA = "Sin categoría"   # literal del contrato

# Los dos huecos del contrato, que no son lo mismo:
#   «Sin datos»      no hay denominador, o no hay selección
#   «No disponible»  hay pedidos, pero ningún registro de pago
ETIQUETA_SIN_DATOS = "Sin datos"
ETIQUETA_NO_DISPONIBLE = "No disponible"

# Advertencias de calidad: la izquierda es la clave que escribe el ETL en el
# manifiesto (T06) o la que calcula el propio dashboard al leer; la derecha, la
# frase que se muestra. Una clave que no esté aquí se muestra tal cual, para
# que una advertencia nueva de T06 se vea en vez de desaparecer.
ETIQUETAS_ADVERTENCIAS = {
    "pedidos_sin_pago": "pedidos sin ningún registro de pago",
    "pedidos_excluidos_retrasos":
        "pedidos fuera del cálculo de retraso por fechas ausentes o "
        "incoherentes",
    "articulos_sin_categoria": "artículos sin categoría",
    "articulos_sin_traduccion": "artículos con categoría sin traducir",
    "traduccion_sin_categoria":
        "artículos con traducción pero sin categoría original (incoherencia "
        "del origen, pendiente de investigar)",
    "pagos_con_cuotas_cero": "registros de pago con cero cuotas",
    "pagos_cero": "registros de pago de importe cero",
    "pagos_tipo_no_definido":
        "registros con un medio de pago no definido o nuevo",
    "diferencias_pagos_productos_flete":
        "pedidos donde el pago no coincide con productos más flete (ya pasa "
        "en el origen; no es un error del cálculo)",
}

# Los dos grupos del gráfico de clientes. Aquí y no en cada módulo, para que
# el cálculo y la leyenda no puedan dejar de coincidir.
GRUPO_UNA_COMPRA = "Una compra"
GRUPO_REPITEN = "Dos o más"

# Fechas en formato español: día/mes/año.
FORMATO_FECHA = "DD/MM/YYYY"      # para los widgets de Streamlit
FORMATO_FECHA_PY = "%d/%m/%Y"     # para strftime
FORMATO_FECHA_HORA_PY = "%d/%m/%Y %H:%M"

# ---------------------------------------------------------------------------
# Estados de Brasil.
#
# Es solo para escribir en pantalla: `customer_state` sigue siendo el código
# de dos letras en los CSV y en todos los cálculos. Esta tabla no toca los
# datos; el dashboard no escribe nunca en ellos.
#
# Los nombres van en portugués, que es como se llaman. Traducir unos sí y
# otros no dejaría una mezcla peor que no traducir ninguno.
# ---------------------------------------------------------------------------

ESTADOS_BRASIL = {
    "AC": "Acre",
    "AL": "Alagoas",
    "AM": "Amazonas",
    "AP": "Amapá",
    "BA": "Bahia",
    "CE": "Ceará",
    "DF": "Distrito Federal",
    "ES": "Espírito Santo",
    "GO": "Goiás",
    "MA": "Maranhão",
    "MG": "Minas Gerais",
    "MS": "Mato Grosso do Sul",
    "MT": "Mato Grosso",
    "PA": "Pará",
    "PB": "Paraíba",
    "PE": "Pernambuco",
    "PI": "Piauí",
    "PR": "Paraná",
    "RJ": "Rio de Janeiro",
    "RN": "Rio Grande do Norte",
    "RO": "Rondônia",
    "RR": "Roraima",
    "RS": "Rio Grande do Sul",
    "SC": "Santa Catarina",
    "SE": "Sergipe",
    "SP": "São Paulo",
    "TO": "Tocantins",
}


def nombre_estado(codigo: str) -> str:
    """'SP' -> 'SP — São Paulo'. Para el filtro, donde el código ayuda.

    Un código que no esté en la tabla se devuelve tal cual: si los datos
    reales traen algo inesperado, se ve, en vez de desaparecer o fallar.
    """
    nombre = ESTADOS_BRASIL.get(codigo)
    return "{} — {}".format(codigo, nombre) if nombre else str(codigo)


def nombre_estado_corto(codigo: str) -> str:
    """'SP' -> 'São Paulo'. Para los ejes, donde el código sobra."""
    return ESTADOS_BRASIL.get(codigo) or str(codigo)

# Importante para no dar a entender lo que el dato no dice (T01, indicador 4):
# NO llamar a esto beneficio, ingresos de Olist ni facturación contable.
ETIQUETA_IMPORTE = "Importe registrado en pagos"
