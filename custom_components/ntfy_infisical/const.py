# SPDX-License-Identifier: MIT
"""Constantes de ntfy · Infisical."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "ntfy_infisical"
NOMBRE: Final = "ntfy Infisical"

# Parámetros del formulario: se guardan en la entrada de esta integración.
CONF_URL: Final = "url"
CONF_PROJECT_ID: Final = "project_id"
CONF_ENVIRONMENT: Final = "environment"
CONF_PATH: Final = "path"
CONF_SECRET_KEY: Final = "secret_key"
CONF_SERVICE_TOKEN: Final = "service_token"
CONF_ENTRY_ID: Final = "entry_id"
CONF_VERIFY_SSL: Final = "verify_ssl"

# Sin estas claves la entrada no está lista: o falta configuración o el almacén
# todavía no descifró el campo `data`.
OBLIGATORIAS: Final = (
    CONF_URL,
    CONF_PROJECT_ID,
    CONF_ENVIRONMENT,
    CONF_PATH,
    CONF_SECRET_KEY,
    CONF_SERVICE_TOKEN,
    CONF_ENTRY_ID,
)

DEFAULT_URL: Final = "https://secure.rosero.one"
DEFAULT_ENVIRONMENT: Final = "prod"
DEFAULT_PATH: Final = "/HA01"
DEFAULT_SECRET_KEY: Final = "NTFY_HA01_TOKEN"

# La integración que se alimenta y el campo donde vive su credencial.
DOMINIO_DESTINO: Final = "ntfy"
CLAVE_CREDENCIAL: Final = "token"

# Espera a que la entrada destino vuelva a cargar tras escribir la credencial.
TIEMPO_ESPERA: Final = 30
PAUSA: Final = 0.5

EVENTO_APLICADO: Final = f"{DOMAIN}_aplicado"
