# SPDX-License-Identifier: MIT
"""Configuración por interfaz: contra qué broker se rota y a qué entrada se aplica.

La validación no rota nada: comprueba que el carnet abre sesión en Infisical y
que el broker responde. Rotar de verdad es trabajo del temporizador o del
servicio, nunca de un formulario.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .broker import error_de_login, esta_cifrada, url_login, url_salud
from .const import (
    CLAVE_URL_DESTINO,
    CONF_BROKER_URL,
    CONF_CLIENT_ID,
    CONF_CLIENT_SECRET,
    CONF_DIAS,
    CONF_ENTRY_ID,
    CONF_IDENTIDAD,
    CONF_INFISICAL_URL,
    CONF_NTFY_URL,
    CONF_TOPIC_PRUEBA,
    CONF_VERIFY_SSL,
    DEFAULT_BROKER_URL,
    DEFAULT_DIAS,
    DEFAULT_INFISICAL_URL,
    DEFAULT_TOPIC_PRUEBA,
    DOMAIN,
    DOMINIO_DESTINO,
)
from .rotacion import pedir_json


class NtfyInfisicalConfigFlow(ConfigFlow, domain=DOMAIN):
    """Alta y reconfiguración de la rotación."""

    VERSION = 2

    def _destinos(self) -> dict[str, str]:
        """Entradas de ntfy entre las que se puede elegir."""
        return {
            entrada.entry_id: entrada.title or entrada.entry_id
            for entrada in self.hass.config_entries.async_entries(DOMINIO_DESTINO)
        }

    def _url_destino(self, entry_id: str) -> str:
        """URL de ntfy tal como la guardó su propia entrada, si se puede leer."""
        entrada = self.hass.config_entries.async_get_entry(entry_id)
        if entrada is None or esta_cifrada(entrada.data):
            return ""
        return str(entrada.data.get(CLAVE_URL_DESTINO) or "")

    def _esquema(
        self, destinos: dict[str, str], datos: dict[str, Any], *, alta: bool
    ) -> vol.Schema:
        secreto = (
            vol.Required(CONF_CLIENT_SECRET)
            if alta
            else vol.Optional(CONF_CLIENT_SECRET, default="")
        )
        elegido = str(datos.get(CONF_ENTRY_ID) or "")
        return vol.Schema(
            {
                vol.Required(
                    CONF_INFISICAL_URL,
                    default=datos.get(CONF_INFISICAL_URL, DEFAULT_INFISICAL_URL),
                ): TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
                vol.Required(
                    CONF_BROKER_URL, default=datos.get(CONF_BROKER_URL, DEFAULT_BROKER_URL)
                ): TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
                vol.Required(CONF_IDENTIDAD, default=datos.get(CONF_IDENTIDAD, "")): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.TEXT)
                ),
                vol.Required(CONF_CLIENT_ID, default=datos.get(CONF_CLIENT_ID, "")): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.TEXT)
                ),
                secreto: TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                vol.Required(CONF_ENTRY_ID, default=elegido): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            {"value": entrada_id, "label": titulo}
                            for entrada_id, titulo in destinos.items()
                        ],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Required(
                    CONF_NTFY_URL,
                    default=datos.get(CONF_NTFY_URL) or self._url_destino(elegido),
                ): TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
                vol.Required(CONF_DIAS, default=datos.get(CONF_DIAS, DEFAULT_DIAS)): NumberSelector(
                    NumberSelectorConfig(min=1, max=365, step=1, mode=NumberSelectorMode.BOX)
                ),
                vol.Required(
                    CONF_TOPIC_PRUEBA,
                    default=datos.get(CONF_TOPIC_PRUEBA, DEFAULT_TOPIC_PRUEBA),
                ): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
                vol.Optional(
                    CONF_VERIFY_SSL, default=bool(datos.get(CONF_VERIFY_SSL, True))
                ): BooleanSelector(),
            }
        )

    async def _async_validar(self, datos: dict[str, Any]) -> str | None:
        """Carnet válido y broker vivo. No crea ni rota ningún token."""
        session = async_get_clientsession(
            self.hass, verify_ssl=bool(datos.get(CONF_VERIFY_SSL, True))
        )
        try:
            status, cuerpo = await pedir_json(
                session,
                "POST",
                url_login(str(datos[CONF_INFISICAL_URL])),
                json={
                    "clientId": datos[CONF_CLIENT_ID],
                    "clientSecret": datos[CONF_CLIENT_SECRET],
                },
            )
        except Exception:
            return "cannot_connect"
        error = error_de_login(status)
        if error is not None:
            return "invalid_auth"
        jwt = (cuerpo or {}).get("accessToken") if isinstance(cuerpo, dict) else None
        if not jwt:
            return "invalid_auth"

        try:
            status, _ = await pedir_json(
                session,
                "GET",
                url_salud(str(datos[CONF_BROKER_URL])),
                headers={"Authorization": f"Bearer {jwt}"},
            )
        except Exception:
            return "broker_inaccesible"
        if status == 403:
            return "ip_no_autorizada"
        if status != 200:
            return "broker_inaccesible"
        if not str(datos.get(CONF_NTFY_URL) or "").strip():
            return "falta_url_ntfy"
        return None

    async def async_step_user(self, datos: dict[str, Any] | None = None) -> ConfigFlowResult:
        destinos = self._destinos()
        if not destinos:
            return self.async_abort(reason="sin_entrada_ntfy")

        errores: dict[str, str] = {}
        if datos is not None:
            await self.async_set_unique_id(f"{datos[CONF_BROKER_URL]}#{datos[CONF_ENTRY_ID]}")
            self._abort_if_unique_id_configured()
            error = await self._async_validar(datos)
            if error:
                errores["base"] = error
            else:
                return self.async_create_entry(
                    title=(
                        f"{datos.get(CONF_IDENTIDAD) or 'ntfy'}"
                        f" → {destinos.get(datos[CONF_ENTRY_ID], '')}"
                    ),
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
            # Sin secreto nuevo se conserva el que ya estaba.
            completo = dict(datos)
            if not completo.get(CONF_CLIENT_SECRET):
                completo[CONF_CLIENT_SECRET] = entrada.data[CONF_CLIENT_SECRET]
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
