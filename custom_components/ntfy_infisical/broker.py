# SPDX-License-Identifier: MIT
"""Habla con el broker de rotación.

Todo lo que decide —cómo se arma una URL, cómo se clasifica una respuesta, qué
forma tiene una credencial de ntfy— vive acá, sin Home Assistant, para poder
probarlo sin levantar nada.
"""

from __future__ import annotations

from typing import Any, Final

PREFIJO: Final = "tk_"


class BrokerError(Exception):
    """No se pudo completar la operación con el broker."""


class BrokerCredencialInvalida(BrokerError):
    """Infisical rechazó el carnet: el client-id o el client-secret no sirven."""


class BrokerSinAutorizacion(BrokerError):
    """El broker conoce el carnet pero no autoriza a esa identidad."""


class BrokerSinToken(BrokerError):
    """El broker no devolvió un token utilizable."""


def normalizar_base(url: str) -> str:
    """Deja la base sin barra final."""
    return url.strip().rstrip("/")


def url_login(base: str) -> str:
    return f"{normalizar_base(base)}/api/v1/auth/universal-auth/login"


def url_rotar(base: str) -> str:
    return f"{normalizar_base(base)}/rotar"


def url_confirmar(base: str) -> str:
    return f"{normalizar_base(base)}/confirmar"


def url_salud(base: str) -> str:
    return f"{normalizar_base(base)}/salud"


def url_cuenta(base: str) -> str:
    """`/v1/account` de ntfy: sirve para probar una credencial sin publicar nada."""
    return f"{normalizar_base(base)}/v1/account"


def url_publicar(base: str, canal: str) -> str:
    return f"{normalizar_base(base)}/{canal.strip('/')}"


def parece_credencial_ntfy(valor: Any) -> bool:
    """Un token de ntfy empieza con `tk_` y sigue con alfanuméricos."""
    if not isinstance(valor, str):
        return False
    if not valor.startswith(PREFIJO) or len(valor) < len(PREFIJO) + 8:
        return False
    return all(caracter.isalnum() or caracter == "_" for caracter in valor)


def es_token_valido(valor: Any) -> bool:
    """Alias con el nombre que usa la rotación."""
    return parece_credencial_ntfy(valor)


def esta_cifrada(datos: dict[str, Any] | None) -> bool:
    """safe_store deja un sobre `__ss_v1__` cuando todavía no descifró el campo."""
    if not datos:
        return False
    return any(isinstance(valor, str) and valor.startswith("__ss_v1__") for valor in datos.values())


def con_credencial(datos: dict[str, Any], token: str) -> dict[str, Any]:
    """Devuelve los datos de la entrada destino con la credencial reemplazada."""
    nuevos = dict(datos)
    nuevos["token"] = token
    return nuevos


def sin_credencial(datos: dict[str, Any]) -> dict[str, Any]:
    """Devuelve los datos de la entrada destino sin la credencial."""
    nuevos = dict(datos)
    nuevos.pop("token", None)
    return nuevos


def hay_que_aplicar(anterior: Any, nuevo: Any) -> bool:
    """Solo se escribe si cambió algo de verdad."""
    return anterior != nuevo


def extraer_token(payload: Any) -> str:
    """Saca el token de la respuesta del broker y valida su forma."""
    if not isinstance(payload, dict):
        raise BrokerSinToken("el broker no devolvió un objeto")
    token = payload.get("token")
    if not parece_credencial_ntfy(token):
        raise BrokerSinToken("el broker no devolvió un token con forma de ntfy")
    return str(token)


def extraer_rotacion(payload: Any) -> str:
    """Saca el identificador de la rotación pendiente."""
    if not isinstance(payload, dict) or not payload.get("rotacion"):
        raise BrokerSinToken("el broker no devolvió el identificador de la rotación")
    return str(payload["rotacion"])


def error_de_login(status: int, _texto: str = "") -> BrokerError | None:
    """Traduce la respuesta del login de Infisical."""
    if status == 200:
        return None
    if status in (400, 401, 403):
        return BrokerCredencialInvalida(f"Infisical rechazó el carnet ({status})")
    return BrokerError(f"Infisical respondió {status}")


def error_de_rotacion(status: int, texto: str = "") -> BrokerError | None:
    """Traduce la respuesta de /rotar."""
    if status == 200:
        return None
    if status in (401, 403):
        return BrokerSinAutorizacion(
            f"el broker no autoriza esta identidad ({status}) {texto}".strip()
        )
    return BrokerError(f"el broker respondió {status} {texto}".strip())


def toca_rotar(ultima: float | None, dias: int, ahora: float) -> bool:
    """¿Pasaron los días? Sin fecha guardada, sí: la primera vez siempre toca."""
    if not ultima:
        return True
    return ahora - float(ultima) >= max(1, int(dias)) * 86400
