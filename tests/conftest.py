# SPDX-License-Identifier: MIT
"""Carga el paquete sin ejecutar `__init__.py`, que importa Home Assistant.

Así las pruebas de `boveda.py` corren con Python pelado: ahí está todo lo que se
decide sin red, sin núcleo y sin credenciales.
"""

import sys
import types
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PAQUETE = RAIZ / "custom_components" / "ntfy_infisical"

for nombre, ruta in (
    ("custom_components", RAIZ / "custom_components"),
    ("custom_components.ntfy_infisical", PAQUETE),
):
    if nombre not in sys.modules:
        modulo = types.ModuleType(nombre)
        modulo.__path__ = [str(ruta)]
        sys.modules[nombre] = modulo

sys.path.insert(0, str(RAIZ))
