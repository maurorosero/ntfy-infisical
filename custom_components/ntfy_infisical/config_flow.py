# SPDX-License-Identifier: MIT
"""Configuración por interfaz: de dónde se lee el secreto y a quién se le aplica."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .boveda import BovedaAuthError, BovedaError, BovedaSinSecreto, parece_credencial_ntfy
from .const import (
    CONF_ENTRY_ID,
    CONF_ENVIRONMENT,
    CONF_PATH,
    CONF_PROJECT_ID,
    CONF_SECRET_KEY,
    CONF_SERVICE_TOKEN,
    CONF_URL,
    CONF_VERIFY_SSL,
    DEFAULT_ENVIRONMENT,
    DEFAULT_PATH,
    DEFAULT_SECRET_KEY,
    DEFAULT_URL,
    DOMAIN,
    DOMINIO_DESTINO,
)
from .sincronizacion import leer_credencial


class NtfyInfisicalConfigFlow(ConfigFlow, domain=DOMAIN):
    """Alta y reconfiguración de la sincronización."""

    VERSION = 1

    def _destinos(self) -> dict[str, str]:
        """Entradas de ntfy entre las que se puede elegir."""
        return {
            entrada.entry_id: entrada.title or entrada.entry_id
            for entrada in self.hass.config_entries.async_entries(DOMINIO_DESTINO)
        }

    def _esquema(
        self, destinos: dict[str, str], datos: dict[str, Any], *, alta: bool
    ) -> vol.Schema:
        token = (
            vol.Required(CONF_SERVICE_TOKEN)
            if alta
            else vol.Optional(CONF_SERVICE_TOKEN, default="")
        )
        return vol.Schema(
            {
                vol.Required(CONF_URL, default=datos.get(CONF_URL, DEFAULT_URL)): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.URL)
                ),
                vol.Required(CONF_PROJECT_ID, default=datos.get(CONF_PROJECT_ID, "")): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.TEXT)
                ),
                vol.Required(
                    CONF_ENVIRONMENT, default=datos.get(CONF_ENVIRONMENT, DEFAULT_ENVIRONMENT)
                ): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
                vol.Required(CONF_PATH, default=datos.get(CONF_PATH, DEFAULT_PATH)): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.TEXT)
                ),
                vol.Required(
                    CONF_SECRET_KEY, default=datos.get(CONF_SECRET_KEY, DEFAULT_SECRET_KEY)
                ): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
                token: TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                vol.Required(CONF_ENTRY_ID, default=datos.get(CONF_ENTRY_ID, "")): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            {"value": entrada_id, "label": titulo}
                            for entrada_id, titulo in destinos.items()
                        ],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(
                    CONF_VERIFY_SSL, default=bool(datos.get(CONF_VERIFY_SSL, True))
                ): BooleanSelector(),
            }
        )

    async def _async_validar(self, datos: dict[str, Any]) -> str | None:
        """Lee el secreto con los datos del formulario. Devuelve la clave de error."""
        destino = self.hass.config_entries.async_get_entry(str(datos[CONF_ENTRY_ID]))
        if destino is None or destino.domain != DOMINIO_DESTINO:
            return "sin_destino"
        session = async_get_clientsession(
            self.hass, verify_ssl=bool(datos.get(CONF_VERIFY_SSL, True))
        )
        try:
            valor = await leer_credencial(session, dict(datos))
        except BovedaAuthError:
            return "invalid_auth"
        except BovedaSinSecreto:
            return "sin_secreto"
        except BovedaError:
            return "cannot_connect"
        if not parece_credencial_ntfy(valor):
            return "credencial_invalida"
        return None

    async def async_step_user(self, datos: dict[str, Any] | None = None) -> ConfigFlowResult:
        destinos = self._destinos()
        if not destinos:
            return self.async_abort(reason="sin_entrada_ntfy")

        errores: dict[str, str] = {}
        if datos is not None:
            await self.async_set_unique_id(
                f"{datos[CONF_URL]}#{datos[CONF_PROJECT_ID]}#{datos[CONF_PATH]}"
                f"#{datos[CONF_SECRET_KEY]}"
            )
            self._abort_if_unique_id_configured()
            error = await self._async_validar(datos)
            if error:
                errores["base"] = error
            else:
                return self.async_create_entry(
                    title=f"{datos[CONF_SECRET_KEY]} ← {datos[CONF_PATH]}",
                    data=datos,
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self._esquema(destinos, datos or {}, alta=True),
            errors=errores,
        )

    async def async_step_reconfigure(self, datos: dict[str, Any] | None = None) -> ConfigFlowResult:
        entrada = self._get_reconfigure_entry()
        destinos = self._destinos()
        errores: dict[str, str] = {}

        if datos is not None:
            # Sin token nuevo se conserva el que ya estaba.
            completo = dict(datos)
            if not completo.get(CONF_SERVICE_TOKEN):
                completo[CONF_SERVICE_TOKEN] = entrada.data[CONF_SERVICE_TOKEN]
            error = await self._async_validar(completo)
            if error:
                errores["base"] = error
            else:
                return self.async_update_and_abort(entrada, data_updates=completo)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self._esquema(destinos, dict(entrada.data), alta=False),
            errors=errores,
        )
