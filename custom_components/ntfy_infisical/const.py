# SPDX-License-Identifier: MIT
"""Constantes de ntfy · Infisical (modo broker)."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "ntfy_infisical"
NOMBRE: Final = "ntfy · rotación por broker"

# Parámetros del formulario: se guardan en la entrada de esta integración.
CONF_INFISICAL_URL: Final = "infisical_url"
CONF_BROKER_URL: Final = "broker_url"
CONF_IDENTIDAD: Final = "identidad"
CONF_CLIENT_ID: Final = "client_id"
CONF_CLIENT_SECRET: Final = "client_secret"
CONF_ENTRY_ID: Final = "entry_id"
CONF_NTFY_URL: Final = "ntfy_url"
CONF_DIAS: Final = "dias"
CONF_TOPIC_PRUEBA: Final = "topic_prueba"
CONF_VERIFY_SSL: Final = "verify_ssl"

# Sin estas claves la entrada no está lista: o falta configuración o el almacén
# todavía no descifró el campo `data`.
OBLIGATORIAS: Final = (
    CONF_INFISICAL_URL,
    CONF_BROKER_URL,
    CONF_CLIENT_ID,
    CONF_CLIENT_SECRET,
    CONF_ENTRY_ID,
    CONF_NTFY_URL,
)

DEFAULT_INFISICAL_URL: Final = "https://secure.rosero.one"
DEFAULT_BROKER_URL: Final = "http://10.8.1.3:8099"
DEFAULT_DIAS: Final = 7
DEFAULT_TOPIC_PRUEBA: Final = "mrhome"

# La integración que se alimenta y el campo donde vive su credencial.
DOMINIO_DESTINO: Final = "ntfy"
CLAVE_CREDENCIAL: Final = "token"
CLAVE_URL_DESTINO: Final = "url"

# Espera a que la entrada destino vuelva a cargar tras escribir la credencial.
TIEMPO_ESPERA: Final = 30
PAUSA: Final = 0.5

# Cada cuánto se pregunta si toca rotar (la rotación mira la fecha guardada).
INTERVALO_COMPROBACION: Final = {"hours": 6}
RETRASO_ARRANQUE: Final = 90

EVENTO_ROTADO: Final = f"{DOMAIN}_rotado"

# Avisos reparables.
AVISO_CREDENCIAL: Final = "credencial_rechazada"
AVISO_BROKER: Final = "broker_inaccesible"
AVISO_SIN_AUTORIZACION: Final = "identidad_sin_autorizacion"
AVISO_ROTACION: Final = "rotacion_fallida"
AVISO_REVOCACION: Final = "revocacion_fallida"
AVISOS: Final = (
    AVISO_CREDENCIAL,
    AVISO_BROKER,
    AVISO_SIN_AUTORIZACION,
    AVISO_ROTACION,
    AVISO_REVOCACION,
)
