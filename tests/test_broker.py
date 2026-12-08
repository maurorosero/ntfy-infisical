# SPDX-License-Identifier: MIT
"""Pruebas de la parte que decide: URLs, respuestas, formas y fechas."""

import pytest

from custom_components.ntfy_infisical.broker import (
    BrokerCredencialInvalida,
    BrokerError,
    BrokerSinAutorizacion,
    BrokerSinToken,
    con_credencial,
    error_de_login,
    error_de_rotacion,
    es_token_valido,
    esta_cifrada,
    extraer_rotacion,
    extraer_token,
    hay_que_aplicar,
    normalizar_base,
    parece_credencial_ntfy,
    sin_credencial,
    toca_rotar,
    url_confirmar,
    url_cuenta,
    url_login,
    url_publicar,
    url_rotar,
    url_salud,
)

BASE = "https://secure.rosero.one"
BROKER = "http://10.8.1.3:8099"


def test_normalizar_base_quita_la_barra_final():
    assert normalizar_base("http://10.8.1.3:8099/") == "http://10.8.1.3:8099"
    assert normalizar_base("  http://10.8.1.3:8099  ") == "http://10.8.1.3:8099"


def test_las_urls_del_broker_son_las_del_contrato():
    assert url_login(BASE) == f"{BASE}/api/v1/auth/universal-auth/login"
    assert url_rotar(BROKER) == f"{BROKER}/rotar"
    assert url_confirmar(BROKER) == f"{BROKER}/confirmar"
    assert url_salud(BROKER) == f"{BROKER}/salud"


def test_las_urls_de_ntfy_son_las_del_contrato():
    assert url_cuenta(BASE) == f"{BASE}/v1/account"
    assert url_publicar(BASE, "mrhome") == f"{BASE}/mrhome"
    assert url_publicar(BASE + "/", "/mrhome/") == f"{BASE}/mrhome"


@pytest.mark.parametrize(
    "valor",
    ["tk_ejemplo_uno", "tk_ejemplo_no_real_2", "tk_EJEMPLO_dos"],
)
def test_reconoce_credenciales_de_ntfy(valor):
    assert parece_credencial_ntfy(valor)
    assert es_token_valido(valor)


@pytest.mark.parametrize(
    "valor",
    [None, "", "tk_", "tk_corto", "sk_abcdefghij", "tk_ con espacio", 12345, {"token": "x"}],
)
def test_rechaza_lo_que_no_es_credencial(valor):
    assert not parece_credencial_ntfy(valor)


def test_extraer_token_del_contrato():
    assert extraer_token({"token": "tk_ejemplo_no_real_1"}) == "tk_ejemplo_no_real_1"


@pytest.mark.parametrize("payload", [{}, {"token": ""}, {"token": "nada"}, [], "texto"])
def test_extraer_token_falla_con_respuestas_raras(payload):
    with pytest.raises(BrokerSinToken):
        extraer_token(payload)


def test_extraer_rotacion_del_contrato():
    assert extraer_rotacion({"rotacion": "rot-1796"}) == "rot-1796"


def test_extraer_rotacion_falla_sin_identificador():
    with pytest.raises(BrokerSinToken):
        extraer_rotacion({"token": "tk_ejemplo_no_real_1"})


def test_login_200_no_es_error():
    assert error_de_login(200) is None


@pytest.mark.parametrize("codigo", [400, 401, 403])
def test_login_rechazado_es_credencial_invalida(codigo):
    assert isinstance(error_de_login(codigo), BrokerCredencialInvalida)


def test_login_caido_no_es_credencial_invalida():
    error = error_de_login(503)
    assert isinstance(error, BrokerError)
    assert not isinstance(error, BrokerCredencialInvalida)


@pytest.mark.parametrize("codigo", [401, 403])
def test_rotacion_sin_autorizacion(codigo):
    assert isinstance(error_de_rotacion(codigo), BrokerSinAutorizacion)


def test_rotacion_con_error_del_broker_no_es_autorizacion():
    error = error_de_rotacion(500, "revocación fallida")
    assert isinstance(error, BrokerError)
    assert not isinstance(error, BrokerSinAutorizacion)
    assert "revocación fallida" in str(error)


def test_con_credencial_no_toca_las_demas_claves():
    datos = {"url": BASE, "username": "ha01", "password": "x"}
    nuevos = con_credencial(datos, "tk_ejemplo_no_real_1")
    assert nuevos["token"] == "tk_ejemplo_no_real_1"
    assert nuevos["url"] == BASE
    assert "token" not in datos


def test_sin_credencial_quita_solo_el_token():
    datos = {"url": BASE, "token": "tk_ejemplo_no_real_1"}
    nuevos = sin_credencial(datos)
    assert "token" not in nuevos
    assert nuevos["url"] == BASE


def test_detecta_un_campo_cifrado_por_el_almacen():
    assert esta_cifrada({"token": "__ss_v1__abc"})
    assert not esta_cifrada({"token": "tk_ejemplo_no_real_1"})
    assert not esta_cifrada({})
    assert not esta_cifrada(None)


def test_solo_escribe_si_cambio():
    assert not hay_que_aplicar("tk_igual", "tk_igual")
    assert hay_que_aplicar("tk_viejo", "tk_nuevo")
    assert hay_que_aplicar(None, "tk_nuevo")


def test_toca_rotar_sin_fecha_previa():
    assert toca_rotar(None, 7, 1_000_000)


def test_toca_rotar_respeta_los_dias():
    ahora = 10_000_000.0
    siete_dias = 7 * 86400
    assert not toca_rotar(ahora - siete_dias + 60, 7, ahora)
    assert toca_rotar(ahora - siete_dias, 7, ahora)


def test_toca_rotar_con_dias_absurdos_no_rota_en_bucle():
    ahora = 10_000_000.0
    assert not toca_rotar(ahora - 3600, 0, ahora)
