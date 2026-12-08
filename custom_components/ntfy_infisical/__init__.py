# SPDX-License-Identifier: MIT
"""ntfy · Infisical: mantiene la credencial de ntfy al día desde la bóveda.

La integración no publica ni suscribe: su único trabajo es leer el secreto de
Infisical y escribirlo en la entrada de la integración `ntfy`, en proceso y sin
usar la API de Home Assistant.
"""

from __future__ import annotations

import asyncio
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import issue_registry as ir

from .boveda import BovedaAuthError, BovedaError, BovedaSinSecreto, esta_cifrada
from .const import DOMAIN, EVENTO_APLICADO, OBLIGATORIAS
from .sincronizacion import SyncError, aplicar

_LOGGER = logging.getLogger(__name__)


class Runtime:
    """Estado vivo de una entrada: la tarea de arranque y la sincronización."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.tarea: asyncio.Task[None] | None = None

    def async_arrancar(self) -> None:
        """Lanza la primera sincronización sin bloquear el arranque de HA."""
        self.tarea = self.hass.async_create_task(self._async_primera())

    async def _async_primera(self) -> None:
        try:
            cambiada = await aplicar(self.hass, self.entry)
        except (BovedaError, SyncError) as err:
            await self._async_avisar(err)
            return
        await self._async_limpiar_aviso()
        if cambiada:
            _LOGGER.info("ntfy_infisical: credencial de ntfy actualizada desde la bóveda")

    async def _async_avisar(self, err: Exception) -> None:
        """Deja un aviso reparable en la interfaz, sin tumbar la integración."""
        if isinstance(err, BovedaAuthError):
            clave = "service_token_invalido"
        elif isinstance(err, BovedaSinSecreto):
            clave = "secreto_ausente"
        elif isinstance(err, SyncError):
            clave = "sincronizacion_fallida"
        else:
            clave = "boveda_inaccesible"
        _LOGGER.warning("ntfy_infisical: %s", err)
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            clave,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=clave,
            translation_placeholders={"detalle": str(err)},
        )

    async def _async_limpiar_aviso(self) -> None:
        for clave in (
            "service_token_invalido",
            "secreto_ausente",
            "sincronizacion_fallida",
            "boveda_inaccesible",
        ):
            ir.async_delete_issue(self.hass, DOMAIN, clave)

    async def async_sincronizar(self) -> None:
        """Servicio manual: aplica y deja el aviso que corresponda."""
        try:
            cambiada = await aplicar(self.hass, self.entry, forzar=True)
        except (BovedaError, SyncError) as err:
            await self._async_avisar(err)
            raise
        await self._async_limpiar_aviso()
        self.hass.bus.async_fire(
            EVENTO_APLICADO, {"entry_id": self.entry.entry_id, "cambiada": cambiada}
        )


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    # Si el almacén cifra `config_entries` y todavía no descifró, la entrada trae
    # el sobre en vez de los parámetros: se reintenta, no se falla.
    if esta_cifrada(entry.data) or any(clave not in entry.data for clave in OBLIGATORIAS):
        raise ConfigEntryNotReady("la entrada todavía no trae sus parámetros")

    runtime = Runtime(hass, entry)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime

    if not hass.services.has_service(DOMAIN, "aplicar"):
        hass.services.async_register(DOMAIN, "aplicar", _aplicar_todas)
    runtime.async_arrancar()
    return True


async def _aplicar_todas(hass: HomeAssistant, _: ServiceCall) -> None:
    """El servicio aplica en cada entrada configurada, no en una sola."""
    for runtime in list(hass.data.get(DOMAIN, {}).values()):
        await runtime.async_sincronizar()


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    runtime: Runtime | None = hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    if runtime is not None and runtime.tarea is not None and not runtime.tarea.done():
        runtime.tarea.cancel()
    if not hass.data.get(DOMAIN):
        hass.services.async_remove(DOMAIN, "aplicar")
    return True
