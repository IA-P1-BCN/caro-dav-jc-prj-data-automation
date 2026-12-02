"""Configuración del dashboard — issue #7 (T07).

TODO lo provisional del dashboard vive en este archivo. Si David o Juan Carlos
cierran un nombre o una ruta distinta, se cambia aquí y nada más.

  - DIRECTORIO_SALIDA  -> lo cierra T02 (#2), "Estructura"
  - PEDIDOS/ARTICULOS/PAGOS -> los cierra T01 (#1), contrato de datos
  - ARCHIVO_MANIFIESTO -> lo cierra T06 (#6); hoy dice "manifiesto/puntero",
    sin decidir. Ver data_loader.identidad_salida().
"""

from pathlib import Path

RAIZ_DASHBOARD = Path(__file__).resolve().parent

# Fixtures propias para desarrollar sin el ETL. Son datos ficticios y la
# interfaz lo anuncia (criterio de T07: "datos ficticios claramente identificados").
DIRECTORIO_FIXTURES = RAIZ_DASHBOARD / "fixtures"

# Salida real del ETL. PROVISIONAL: la ruta definitiva la fija T02.
DIRECTORIO_SALIDA = Path("output")

# Variable de entorno para apuntar a otra carpeta sin tocar el código.
VARIABLE_ENTORNO_DATOS = "DASHBOARD_DATA_DIR"

ARCHIVOS = {
    "pedidos": "pedidos.csv",
    "articulos": "articulos.csv",
    "pagos": "pagos.csv",
}

# PROVISIONAL: nombre del archivo que marca una generación completa (T06).
ARCHIVO_MANIFIESTO = "_manifiesto.json"

# ---------------------------------------------------------------------------
# Nombres de columna.  Izquierda: nombre interno, estable, usado en todo el
# dashboard.  Derecha: nombre en el CSV, PROVISIONAL hasta que T01 lo cierre.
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
