# SPDX-License-Identifier: MIT
"""Verifica los assets de marca y las traducciones, sin dependencias.

Lee la cabecera IHDR del PNG para el tamaño: no hace falta Pillow en el CI.
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
MARCA = RAIZ / "custom_components" / "ntfy_infisical" / "brand"
ESPERADO = {"icon.png": 256, "logo.png": 256}


def tamano_png(ruta: Path) -> tuple[int, int]:
    datos = ruta.read_bytes()
    if not datos.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError(f"{ruta.name}: no es PNG")
    ancho, alto = struct.unpack(">II", datos[16:24])
    return ancho, alto


def main() -> int:
    errores = []
    for nombre, lado in ESPERADO.items():
        ruta = MARCA / nombre
        if not ruta.exists():
            errores.append(f"falta {nombre}")
            continue
        ancho, alto = tamano_png(ruta)
        if (ancho, alto) != (lado, lado):
            errores.append(f"{nombre}: {ancho}x{alto}, se esperaba {lado}x{lado}")
        if ruta.stat().st_size > 300_000:
            errores.append(f"{nombre}: {ruta.stat().st_size} bytes, demasiado pesado")

    traducciones = RAIZ / "custom_components" / "ntfy_infisical" / "translations"
    for archivo in sorted(traducciones.glob("*.json")):
        try:
            json.loads(archivo.read_text())
        except json.JSONDecodeError as err:
            errores.append(f"{archivo.name}: {err}")
    if not any(traducciones.glob("*.json")):
        errores.append("no hay traducciones")

    for error in errores:
        print("ERROR:", error)
    if not errores:
        print(f"marca y traducciones ok: {', '.join(ESPERADO)}")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
