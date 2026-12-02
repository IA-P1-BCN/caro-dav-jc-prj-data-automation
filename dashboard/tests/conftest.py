"""Deja importables los módulos del dashboard durante las pruebas.

PROVISIONAL: la estructura de pruebas del repositorio la define T02 (#2). Si
allí se decide otra ubicación o una configuración de pytest en la raíz, este
archivo sobra y se borra.
"""

import sys
from pathlib import Path

RAIZ_DASHBOARD = Path(__file__).resolve().parents[1]
CARPETA_PRUEBAS = Path(__file__).resolve().parent

# La raíz, para importar los módulos del dashboard; la carpeta de pruebas,
# para importar `ayudas.py`, que comparten varios archivos de test.
for ruta in (RAIZ_DASHBOARD, CARPETA_PRUEBAS):
    if str(ruta) not in sys.path:
        sys.path.insert(0, str(ruta))
