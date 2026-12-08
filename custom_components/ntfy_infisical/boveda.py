# SPDX-License-Identifier: MIT
"""Lectura de la bóveda: URL, interpretación de la respuesta y decisiones.

Este módulo no importa Home Assistant a propósito: acá vive todo lo que se puede
decidir sin red y sin el núcleo, y por eso es lo que cubren las pruebas.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any
from urllib.parse import quote, urlencode

from .const import CLAVE_CREDENCIAL

# Marca con la que un almacén de secretos envuelve el `data` de una entrada.
MARCA_CIFRADO = "__ss_v1__"

# Las credenciales de ntfy son `tk_` seguidas de 30 caracteres.
PATRON_NTFY = re.compile(r"^tk_[A-Za-z0-9]{20,}$")


class BovedaError(Exception):
    """Falla genérica al hablar con la bóveda."""


class BovedaAuthError(BovedaError):
    """El service token no sirve o no alcanza para esa ruta."""


class BovedaSinSecreto(BovedaError):
    """La respuesta llegó, pero no trae el secreto pedido."""


def url_secreto(base: str, project_id: str, environment: str, path: str, clave: str) -> str:
    """Arma la URL de lectura de un secreto en la API v3 de Infisical."""
    ruta = path if path.startswith("/") else f"/{path}"
    consulta = urlencode(
        {
            "workspaceId": project_id,
            "environment": environment,
            "secretPath": ruta,
        }
    )
    return f"{base.rstrip('/')}/api/v3/secrets/raw/{quote(clave, safe='')}?{consulta}"


def extraer(payload: Any) -> str:
    """Devuelve el valor del secreto, o falla si la respuesta no lo trae."""
    try:
        valor = payload["secret"]["secretValue"]
    except (KeyError, TypeError) as err:
        raise BovedaSinSecreto("la respuesta no trae 'secret.secretValue'") from err
    texto = str(valor or "").strip()
    if not texto:
        raise BovedaSinSecreto("el secreto está vacío")
    return texto


def error_de_respuesta(status: int, cuerpo: str) -> BovedaError | None:
    """Traduce la respuesta de la bóveda a la excepción que corresponde.

    Infisical responde 404 con mensajes distintos según la causa, y uno de ellos
    es el token inválido: por eso no alcanza con mirar el código de estado.
    """
    mensaje = (cuerpo or "").strip().lower()
    if status in (401, 403) or "service token" in mensaje:
        return BovedaAuthError("la bóveda no reconoce el token del servicio")
    if status == 404:
        if "secret with name" in mensaje:
            return BovedaSinSecreto("ese secreto no existe en la bóveda")
        if "folder with path" in mensaje:
            return BovedaError("esa carpeta no existe en la bóveda")
        return BovedaError("la bóveda respondió 404 sin más detalle")
    if status == 200:
        return None
    return BovedaError(f"la bóveda respondió {status}")


def parece_credencial_ntfy(valor: str) -> bool:
    """Comprueba la forma de una credencial de ntfy antes de escribirla."""
    return bool(PATRON_NTFY.match(valor or ""))


def hay_que_aplicar(actual: str | None, nuevo: str) -> bool:
    """Solo se escribe si el valor cambió: escribirlo igual recarga en vano."""
    return (actual or "") != (nuevo or "")


def esta_cifrada(data: Mapping[str, Any] | None) -> bool:
    """Detecta el sobre cifrado de un almacén de secretos."""
    return MARCA_CIFRADO in (data or {})


def con_credencial(data: Mapping[str, Any] | None, valor: str) -> dict[str, Any]:
    """Copia el `data` de la entrada con la credencial puesta."""
    resultado = dict(data or {})
    resultado[CLAVE_CREDENCIAL] = valor
    return resultado


def sin_credencial(data: Mapping[str, Any] | None) -> dict[str, Any]:
    """Copia el `data` de la entrada sin la credencial, para volver atrás."""
    return {clave: valor for clave, valor in (data or {}).items() if clave != CLAVE_CREDENCIAL}
