"""Deja importables los módulos del dashboard durante las pruebas.

PROVISIONAL: la estructura de pruebas del repositorio la define T02 (#2). Si
allí se decide otra ubicación o una configuración de pytest en la raíz, este
archivo sobra y se borra.
"""

import sys
from pathlib import Path

RAIZ_DASHBOARD = Path(__file__).resolve().parents[1]

if str(RAIZ_DASHBOARD) not in sys.path:
    sys.path.insert(0, str(RAIZ_DASHBOARD))
