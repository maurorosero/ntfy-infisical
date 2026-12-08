# SPDX-License-Identifier: MIT
"""Rota la credencial de ntfy pidiéndosela al broker y la aplica a su entrada.

La escritura no pasa por la API de Home Assistant: se hace en proceso con
`async_update_entry`, así que esta integración no necesita ninguna credencial de
Home Assistant. El token anterior lo revoca el broker solo cuando la rotación se
confirma, y el cliente no lo ve nunca.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .broker import (
    BrokerCredencialInvalida,
    BrokerError,
    BrokerSinAutorizacion,
    BrokerSinToken,
    con_credencial,
    error_de_login,
    error_de_rotacion,
    es_token_valido,
    extraer_rotacion,
    extraer_token,
    toca_rotar,
    url_confirmar,
    url_cuenta,
    url_login,
    url_publicar,
    url_rotar,
)
from .const import (
    CLAVE_CREDENCIAL,
    CONF_BROKER_URL,
    CONF_CLIENT_ID,
    CONF_CLIENT_SECRET,
    CONF_DIAS,
    CONF_ENTRY_ID,
    CONF_INFISICAL_URL,
    CONF_NTFY_URL,
    CONF_TOPIC_PRUEBA,
    CONF_VERIFY_SSL,
    DEFAULT_DIAS,
    DEFAULT_TOPIC_PRUEBA,
    PAUSA,
    TIEMPO_ESPERA,
)

_LOGGER = logging.getLogger(__name__)


class RotacionError(Exception):
    """La rotación no se pudo completar."""


async def pedir_json(
    session: aiohttp.ClientSession, metodo: str, url: str, **kwargs: Any
) -> tuple[int, Any]:
    """Pide una URL y devuelve código y cuerpo, sin lanzar por códigos de error."""
    async with asyncio.timeout(TIEMPO_ESPERA):
        async with session.request(metodo, url, **kwargs) as respuesta:
            try:
                cuerpo = await respuesta.json(content_type=None)
            except Exception:
                cuerpo = await respuesta.text()
            return respuesta.status, cuerpo


async def pedir_token(
    session: aiohttp.ClientSession, config: dict[str, Any]
) -> tuple[str, str, str]:
    """Se autentica con el carnet y pide la rotación.

    Devuelve (token nuevo, identificador de la rotación, jwt) para poder confirmar
    o anular después.
    """
    status, cuerpo = await pedir_json(
        session,
        "POST",
        url_login(str(config[CONF_INFISICAL_URL])),
        json={
            "clientId": config[CONF_CLIENT_ID],
            "clientSecret": config[CONF_CLIENT_SECRET],
        },
    )
    error = error_de_login(status)
    if error is not None:
        raise error
    jwt = (cuerpo or {}).get("accessToken") if isinstance(cuerpo, dict) else None
    if not jwt:
        raise BrokerError("Infisical no devolvió un carnet de sesión")

    status, cuerpo = await pedir_json(
        session,
        "POST",
        url_rotar(str(config[CONF_BROKER_URL])),
        json={},
        headers={"Authorization": f"Bearer {jwt}"},
    )
    error = error_de_rotacion(status, str(cuerpo)[:120])
    if error is not None:
        raise error
    return extraer_token(cuerpo), extraer_rotacion(cuerpo), str(jwt)


async def confirmar(
    session: aiohttp.ClientSession,
    config: dict[str, Any],
    jwt: str,
    rotacion: str,
    *,
    ok: bool,
) -> bool:
    """Cierra la rotación. Con `ok` el broker revoca el token anterior."""
    try:
        status, _ = await pedir_json(
            session,
            "POST",
            url_confirmar(str(config[CONF_BROKER_URL])),
            json={"rotacion": rotacion, "ok": ok},
            headers={"Authorization": f"Bearer {jwt}"},
        )
    except (TimeoutError, aiohttp.ClientError) as err:
        _LOGGER.warning("ntfy_infisical: no pude confirmar la rotación: %s", err)
        return False
    if status != 200:
        _LOGGER.warning("ntfy_infisical: el broker no confirmó la rotación (%s)", status)
        return False
    return True


async def probar_token(session: aiohttp.ClientSession, config: dict[str, Any], token: str) -> int:
    """Pregunta a ntfy si la credencial sirve. 200 es que sí."""
    try:
        async with asyncio.timeout(TIEMPO_ESPERA):
            async with session.get(
                url_cuenta(str(config[CONF_NTFY_URL])),
                headers={"Authorization": f"Bearer {token}"},
            ) as respuesta:
                return respuesta.status
    except (TimeoutError, aiohttp.ClientError) as err:
        _LOGGER.debug("no pude probar la credencial: %s", err)
        return 0


async def publicar_prueba(
    session: aiohttp.ClientSession, config: dict[str, Any], token: str
) -> int:
    """Publica un mensaje corto al canal de prueba con la credencial nueva."""
    canal = str(config.get(CONF_TOPIC_PRUEBA) or DEFAULT_TOPIC_PRUEBA)
    try:
        async with asyncio.timeout(TIEMPO_ESPERA):
            async with session.post(
                url_publicar(str(config[CONF_NTFY_URL]), canal),
                data=b"credencial de ntfy rotada",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Title": "ntfy rotado",
                    "Priority": "default",
                    "Tags": "arrows_counterclockwise",
                },
            ) as respuesta:
                return respuesta.status
    except (TimeoutError, aiohttp.ClientError) as err:
        _LOGGER.debug("no pude publicar la prueba: %s", err)
        return 0


async def _esperar_carga(hass: HomeAssistant, entry_id: str) -> bool:
    """Espera a que la entrada destino vuelva a quedar cargada."""
    for _ in range(int(TIEMPO_ESPERA / PAUSA)):
        await asyncio.sleep(PAUSA)
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is not None and entry.state is ConfigEntryState.LOADED:
            return True
    return False


async def rotar(
    hass: HomeAssistant, entry: ConfigEntry, ultima: float | None, *, forzar: bool = False
) -> dict[str, Any]:
    """Hace la rotación completa y devuelve qué pasó.

    Nunca deja la entrada de ntfy con una credencial que no funcione: valida
    antes de escribir y, si la entrada no vuelve a cargar, restaura la anterior.
    """
    config = dict(entry.data)
    dias = int(config.get(CONF_DIAS) or DEFAULT_DIAS)
    if not forzar and not toca_rotar(ultima, dias, time.time()):
        return {"rotada": False, "motivo": "todavía no toca"}

    destino = hass.config_entries.async_get_entry(str(config[CONF_ENTRY_ID]))
    if destino is None:
        raise RotacionError("la entrada de ntfy configurada ya no existe")

    session = async_get_clientsession(hass, verify_ssl=bool(config.get(CONF_VERIFY_SSL, True)))

    try:
        token, rotacion, jwt = await pedir_token(session, config)
    except (TimeoutError, aiohttp.ClientError) as err:
        raise BrokerError(f"no pude hablar con el broker: {err}") from err

    if not es_token_valido(token):
        await confirmar(session, config, jwt, rotacion, ok=False)
        raise BrokerSinToken("el token recibido no tiene forma de ntfy")

    estado_token = await probar_token(session, config, token)
    if estado_token != 200:
        await confirmar(session, config, jwt, rotacion, ok=False)
        raise RotacionError(f"el token nuevo no sirve contra ntfy ({estado_token})")

    anterior = destino.data.get(CLAVE_CREDENCIAL)
    hass.config_entries.async_update_entry(destino, data=con_credencial(dict(destino.data), token))
    await hass.config_entries.async_reload(destino.entry_id)

    if not await _esperar_carga(hass, destino.entry_id):
        _LOGGER.error("ntfy_infisical: la entrada no cargó con la credencial nueva; restauro")
        datos = dict(destino.data)
        if anterior:
            datos[CLAVE_CREDENCIAL] = anterior
        else:
            datos.pop(CLAVE_CREDENCIAL, None)
        hass.config_entries.async_update_entry(destino, data=datos)
        await hass.config_entries.async_reload(destino.entry_id)
        await confirmar(session, config, jwt, rotacion, ok=False)
        raise RotacionError("la entrada de ntfy no cargó; se restauró la credencial anterior")

    codigo = await publicar_prueba(session, config, token)
    if codigo in (401, 403):
        await confirmar(session, config, jwt, rotacion, ok=False)
        raise RotacionError(f"ntfy rechazó la publicación de prueba ({codigo})")
    if codigo != 200:
        _LOGGER.warning("ntfy_infisical: la publicación de prueba devolvió %s", codigo)

    revocado = await confirmar(session, config, jwt, rotacion, ok=True)
    return {
        "rotada": True,
        "rotacion": rotacion,
        "revocado": revocado,
        "token": f"{token[:8]}…",
    }


__all__ = [
    "BrokerCredencialInvalida",
    "BrokerSinAutorizacion",
    "RotacionError",
    "confirmar",
    "pedir_token",
    "probar_token",
    "publicar_prueba",
    "rotar",
]
