# SPDX-License-Identifier: MIT
"""Trae la credencial de la bóveda y la aplica a la entrada de ntfy.

La escritura no pasa por la API de Home Assistant: se hace en proceso con
`async_update_entry`, así que no hace falta ninguna credencial de Home Assistant.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .boveda import (
    BovedaError,
    con_credencial,
    error_de_respuesta,
    extraer,
    hay_que_aplicar,
    parece_credencial_ntfy,
    sin_credencial,
    url_secreto,
)
from .const import (
    CLAVE_CREDENCIAL,
    CONF_ENTRY_ID,
    CONF_ENVIRONMENT,
    CONF_PATH,
    CONF_PROJECT_ID,
    CONF_SECRET_KEY,
    CONF_SERVICE_TOKEN,
    CONF_URL,
    CONF_VERIFY_SSL,
    PAUSA,
    TIEMPO_ESPERA,
)

_LOGGER = logging.getLogger(__name__)


class SyncError(Exception):
    """La sincronización no se pudo completar y no es un problema de red."""


async def leer_credencial(session: aiohttp.ClientSession, config: dict[str, Any]) -> str:
    """Pide el secreto a la bóveda y devuelve su valor."""
    url = url_secreto(
        str(config[CONF_URL]),
        str(config[CONF_PROJECT_ID]),
        str(config[CONF_ENVIRONMENT]),
        str(config[CONF_PATH]),
        str(config[CONF_SECRET_KEY]),
    )
    cabeceras = {"Authorization": f"Bearer {config[CONF_SERVICE_TOKEN]}"}
    try:
        async with asyncio.timeout(TIEMPO_ESPERA):
            async with session.get(url, headers=cabeceras) as respuesta:
                if respuesta.status != 200:
                    texto = await respuesta.text()
                    error = error_de_respuesta(respuesta.status, texto)
                    raise (
                        error
                        if error is not None
                        else BovedaError(f"la bóveda respondió {respuesta.status}")
                    )
                payload = await respuesta.json(content_type=None)
    except BovedaError:
        raise
    except (TimeoutError, aiohttp.ClientError) as err:
        raise BovedaError(f"no pude hablar con la bóveda: {err}") from err
    return extraer(payload)


async def _esperar_carga(hass: HomeAssistant, entry_id: str) -> bool:
    """Espera a que la entrada destino vuelva a quedar cargada."""
    vueltas = int(TIEMPO_ESPERA / PAUSA)
    for _ in range(vueltas):
        await asyncio.sleep(PAUSA)
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is not None and entry.state is ConfigEntryState.LOADED:
            return True
    return False


async def aplicar(hass: HomeAssistant, entry: ConfigEntry, *, forzar: bool = False) -> bool:
    """Aplica la credencial de la bóveda a la entrada de ntfy.

    Devuelve `True` si hubo cambio y `False` si ya estaba al día. Si la entrada
    destino no vuelve a cargar, restaura el valor anterior y falla.
    """
    config = dict(entry.data)
    session = async_get_clientsession(hass, verify_ssl=bool(config.get(CONF_VERIFY_SSL, True)))
    valor = await leer_credencial(session, config)
    if not parece_credencial_ntfy(valor):
        raise SyncError("el secreto de la bóveda no tiene forma de credencial de ntfy")

    destino = hass.config_entries.async_get_entry(str(config[CONF_ENTRY_ID]))
    if destino is None:
        raise SyncError("la entrada de ntfy configurada ya no existe")

    anterior = destino.data.get(CLAVE_CREDENCIAL)
    if not forzar and not hay_que_aplicar(anterior, valor):
        return False

    hass.config_entries.async_update_entry(destino, data=con_credencial(destino.data, valor))
    await hass.config_entries.async_reload(destino.entry_id)

    if await _esperar_carga(hass, destino.entry_id):
        return True

    _LOGGER.error(
        "ntfy_infisical: la entrada no cargó con la credencial nueva; restauro la anterior"
    )
    restaurar = con_credencial(destino.data, anterior) if anterior else sin_credencial(destino.data)
    hass.config_entries.async_update_entry(destino, data=restaurar)
    await hass.config_entries.async_reload(destino.entry_id)
    raise SyncError("la entrada de ntfy no cargó con la credencial nueva; se restauró la anterior")
