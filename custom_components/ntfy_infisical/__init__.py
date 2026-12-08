# SPDX-License-Identifier: MIT
"""ntfy · rotación por broker.

Esta integración no publica ni suscribe: le pide al broker una credencial nueva
de ntfy, la aplica a la entrada de la integración `ntfy` y confirma la rotación
para que el broker revoque la anterior. Se dispara sola cada N días, al arrancar
y por el servicio `ntfy_infisical.rotar`.
"""

from __future__ import annotations

import logging
import time
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_call_later, async_track_time_interval
from homeassistant.helpers.storage import Store

from .broker import (
    BrokerCredencialInvalida,
    BrokerError,
    BrokerSinAutorizacion,
    BrokerSinToken,
    esta_cifrada,
)
from .const import (
    AVISO_BROKER,
    AVISO_CREDENCIAL,
    AVISO_REVOCACION,
    AVISO_ROTACION,
    AVISO_SIN_AUTORIZACION,
    AVISOS,
    DOMAIN,
    EVENTO_ROTADO,
    INTERVALO_COMPROBACION,
    OBLIGATORIAS,
    RETRASO_ARRANQUE,
)
from .rotacion import RotacionError, rotar

_LOGGER = logging.getLogger(__name__)

SERVICIO = "rotar"


class Runtime:
    """Estado vivo de una entrada: el almacén, los temporizadores y el cerrojo."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self._en_curso = False
        self._cancelar: list[Any] = []

    async def async_ultima(self) -> float | None:
        datos = await self.store.async_load() or {}
        ultima = datos.get("ultima")
        return float(ultima) if ultima else None

    async def async_rotar(self, *, forzar: bool = False) -> dict[str, Any]:
        """Rota si toca. Un intento a la vez: dos a la vez dejarían dos tokens."""
        if self._en_curso:
            return {"rotada": False, "motivo": "ya hay una rotación en curso"}
        self._en_curso = True
        try:
            resultado = await rotar(self.hass, self.entry, await self.async_ultima(), forzar=forzar)
        except BrokerCredencialInvalida as err:
            self._avisar(AVISO_CREDENCIAL, str(err))
            raise
        except BrokerSinAutorizacion as err:
            self._avisar(AVISO_SIN_AUTORIZACION, str(err))
            raise
        except (BrokerError, BrokerSinToken) as err:
            self._avisar(AVISO_BROKER, str(err))
            raise
        except RotacionError as err:
            self._avisar(AVISO_ROTACION, str(err))
            raise
        finally:
            self._en_curso = False

        for clave in AVISOS:
            ir.async_delete_issue(self.hass, DOMAIN, clave)

        if resultado.get("rotada"):
            await self.store.async_save(
                {
                    "ultima": time.time(),
                    "rotacion": resultado.get("rotacion"),
                    "identidad": self.entry.data.get("identidad"),
                }
            )
            if not resultado.get("revocado"):
                self._avisar(
                    AVISO_REVOCACION,
                    "el token nuevo quedó en uso pero el anterior no se pudo revocar",
                )
            self.hass.bus.async_fire(
                EVENTO_ROTADO,
                {
                    "entry_id": self.entry.entry_id,
                    "rotacion": resultado.get("rotacion"),
                    "revocado": resultado.get("revocado"),
                },
            )
            _LOGGER.info(
                "ntfy_infisical: credencial rotada (%s) · anterior revocado: %s",
                resultado.get("token"),
                resultado.get("revocado"),
            )
        else:
            _LOGGER.debug("ntfy_infisical: %s", resultado.get("motivo"))
        return resultado

    def _avisar(self, clave: str, detalle: str) -> None:
        """Deja un aviso reparable, sin tumbar la integración."""
        _LOGGER.warning("ntfy_infisical: %s", detalle)
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            clave,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=clave,
            translation_placeholders={"detalle": detalle[:250]},
        )

    async def _async_intentar(self, _ahora: Any = None) -> None:
        """Una pasada: si falla, el aviso ya quedó y no se propaga a HA."""
        try:
            await self.async_rotar()
        except Exception:
            return

    @callback
    def async_programar(self) -> None:
        """Primera pasada tras el arranque y luego una comprobación periódica."""
        self._cancelar.append(async_call_later(self.hass, RETRASO_ARRANQUE, self._async_intentar))
        self._cancelar.append(
            async_track_time_interval(
                self.hass, self._async_intentar, timedelta(**INTERVALO_COMPROBACION)
            )
        )

    @callback
    def async_parar(self) -> None:
        for cancelar in self._cancelar:
            cancelar()
        self._cancelar.clear()


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    # Si el almacén cifra `config_entries` y todavía no descifró, la entrada trae
    # el sobre en vez de los parámetros: se reintenta, no se falla.
    if esta_cifrada(entry.data) or any(clave not in entry.data for clave in OBLIGATORIAS):
        raise ConfigEntryNotReady("la entrada todavía no trae sus parámetros")

    runtime = Runtime(hass, entry)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime

    if not hass.services.has_service(DOMAIN, SERVICIO):
        hass.services.async_register(DOMAIN, SERVICIO, _rotar_todas)

    runtime.async_programar()
    return True


async def _rotar_todas(hass: HomeAssistant, llamada: ServiceCall) -> None:
    """El servicio rota en cada entrada configurada, no en una sola."""
    forzar = bool(llamada.data.get("forzar", True))
    for runtime in list(hass.data.get(DOMAIN, {}).values()):
        await runtime.async_rotar(forzar=forzar)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    runtime: Runtime | None = hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    if runtime is not None:
        runtime.async_parar()
    if not hass.data.get(DOMAIN):
        hass.services.async_remove(DOMAIN, SERVICIO)
    return True
