# Contenedor del dashboard - issue #7 (T07).
#
# Reparto de responsabilidades, para que no haya dudas al revisar:
#   - este archivo es de T07 (Carolay). T03 (#3) dice: "los Dockerfiles de
#     los dos ultimos pertenecen a T05 y T07".
#   - la entrada del servicio en compose.yaml es de T03 (Juan Carlos).
#
# PROVISIONAL: la ruta de este archivo (dashboard/Dockerfile) es una
# convencion que va con `build: ./dashboard`, no un acuerdo. La estructura
# del repositorio la cierra T02 (#2).
#
# Aqui no hay cliente de MySQL a proposito: el dashboard lee CSV y no
# necesita credenciales de base de datos.

# Version de parche exacta, no `3.12-slim`: dos personas construyendo en
# dias distintos tendrian interpretes distintos. Se elige por etiqueta y no
# por digest a proposito, porque la etiqueta cubre las dos arquitecturas que
# usa el equipo (amd64 en Windows, arm64 en el Mac de David).
FROM python:3.12.16-slim

# Sin .pyc y con salida sin buffer, para que los logs se vean en Compose.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Las dependencias en una capa aparte: cambiar el codigo no reinstala todo.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . /app/dashboard

# No corre como root. El dashboard solo lee: los CSV llegan montados en solo
# lectura y no escribe nada en el repositorio, asi que no necesita permisos
# sobre /app. El usuario tiene su propio home porque Streamlit escribe ahi
# su configuracion.
RUN useradd --create-home --uid 10001 panel
USER panel

# DASHBOARD_DATA_DIR no se fija aqui a proposito.
#
# Si se fijara, el contenedor tomaria siempre la rama de configuracion
# explicita y nunca llegaria a las fixtures: sin un `output/` montado
# mostraria la pantalla de error en vez del modo demostracion. Y el criterio
# de aceptacion de T07 pide un contenedor accesible "con datos ficticios
# claramente identificados".
#
# Asi, el contenedor arranca solo y ensena las fixtures con su aviso. Cuando
# haya salida real, Compose monta la carpeta en solo lectura y define la
# variable: el dashboard consume los CSV, no los produce.
#   environment: [DASHBOARD_DATA_DIR=/app/output]
#   volumes: ["./output:/app/output:ro"]
# PROVISIONAL: la ruta definitiva la fija T02 y el servicio es de T03.

EXPOSE 8501

# urllib en vez de curl: la imagen slim no trae curl y no merece la pena
# instalarlo solo para esto. urlopen ya lanza excepcion si no responde 200,
# asi que el codigo de salida sale solo.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health', timeout=4)"

CMD ["streamlit", "run", "dashboard/app.py", \
     "--server.port=8501", \
     "--server.address=0.0.0.0", \
     "--browser.gatherUsageStats=false"]
