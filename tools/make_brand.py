# SPDX-License-Identifier: MIT
"""Dibuja icon.png sin dependencias (PNG a mano con zlib).

El dibujo es un candado: la credencial que la integración mantiene bajo llave.
No se genera un logo aparte: hassfest avisa si es idéntico al icono, y Home
Assistant usa el icono cuando falta el logo.
"""

from __future__ import annotations

import struct
import sys
import zlib
from pathlib import Path

FONDO = (16, 24, 40, 255)
ORO = (212, 160, 74, 255)


def en_redondeado(x: float, y: float, x0: float, y0: float, x1: float, y1: float, r: float) -> bool:
    """Interior de un rectángulo de esquinas redondeadas."""
    if not (x0 <= x <= x1 and y0 <= y <= y1):
        return False
    cx = min(max(x, x0 + r), x1 - r)
    cy = min(max(y, y0 + r), y1 - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def dibujar(lado: int) -> bytes:
    m = lado * 0.08
    cuerpo = (lado * 0.25, lado * 0.52, lado * 0.75, lado * 0.85, lado * 0.07)
    arco_x, arco_y = lado * 0.50, lado * 0.45
    arco_out, arco_in = lado * 0.155, lado * 0.095
    arco_base = lado * 0.545          # el arco baja hasta acá
    ojo = (lado * 0.50, lado * 0.655, lado * 0.038)

    filas = []
    for y in range(lado):
        fila = bytearray([0])
        for x in range(lado):
            if not en_redondeado(x, y, m, m, lado - m, lado - m, lado * 0.22):
                fila += bytes(FONDO[:3] + (0,))
                continue

            color = FONDO
            if en_redondeado(x, y, *cuerpo):
                color = ORO

            distancia = ((x - arco_x) ** 2 + (y - arco_y) ** 2) ** 0.5
            medio = (arco_out + arco_in) / 2
            grosor = (arco_out - arco_in) / 2
            if arco_in <= distancia <= arco_out and y <= arco_base:
                color = ORO
            # las patas del arco entran al cuerpo
            if arco_base < y <= cuerpo[1] + lado * 0.01:
                if abs(abs(x - arco_x) - medio) <= grosor:
                    color = ORO
            # ojo de la cerradura
            if (x - ojo[0]) ** 2 + (y - ojo[1]) ** 2 <= ojo[2] ** 2:
                color = FONDO
            if abs(x - ojo[0]) <= ojo[2] * 0.5 and ojo[1] <= y <= ojo[1] + lado * 0.085:
                color = FONDO
            fila += bytes(color[:3] + (255,))
        filas.append(bytes(fila))
    crudo = b"".join(filas)

    def trozo(tipo: bytes, datos: bytes) -> bytes:
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(
            ">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF
        )

    cabecera_png = struct.pack(">IIBBBBB", lado, lado, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + trozo(b"IHDR", cabecera_png)
        + trozo(b"IDAT", zlib.compress(crudo, 9))
        + trozo(b"IEND", b"")
    )


def main() -> int:
    destino = Path(__file__).resolve().parents[1] / "custom_components" / "ntfy_infisical" / "brand"
    destino.mkdir(parents=True, exist_ok=True)
    for nombre, lado in (("icon.png", 256),):
        (destino / nombre).write_bytes(dibujar(lado))
        print(f"{nombre}: {lado}x{lado}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
