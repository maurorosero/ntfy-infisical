# SPDX-License-Identifier: MIT
"""Pruebas de la parte que decide: URL, respuesta, forma y escritura."""

import pytest

from custom_components.ntfy_infisical.boveda import (
    BovedaAuthError,
    BovedaError,
    BovedaSinSecreto,
    con_credencial,
    error_de_respuesta,
    esta_cifrada,
    extraer,
    hay_que_aplicar,
    parece_credencial_ntfy,
    sin_credencial,
    url_secreto,
)

BASE = "https://secure.rosero.one"
PROYECTO = "1ad61f73-8c78-43cc-94c9-f2b5d178fca9"


def test_url_secreto_arma_consulta_completa():
    url = url_secreto(BASE, PROYECTO, "prod", "/HA01", "NTFY_HA01_TOKEN")
    assert url.startswith(f"{BASE}/api/v3/secrets/raw/NTFY_HA01_TOKEN?")
    assert f"workspaceId={PROYECTO}" in url
    assert "environment=prod" in url
    assert "secretPath=%2FHA01" in url


@pytest.mark.parametrize("ruta", ["HA01", "/HA01"])
def test_url_secreto_acepta_ruta_con_y_sin_barra(ruta):
    url = url_secreto(BASE, PROYECTO, "prod", ruta, "CLAVE")
    assert "secretPath=%2FHA01" in url


def test_url_secreto_no_duplica_la_barra_del_servidor():
    url = url_secreto(f"{BASE}/", PROYECTO, "prod", "/HA01", "CLAVE")
    assert "//api" not in url
    assert url.startswith(f"{BASE}/api/v3/secrets/raw/CLAVE?")


def test_extraer_devuelve_el_valor():
    assert extraer({"secret": {"secretValue": " tk_abc "}}) == "tk_abc"


@pytest.mark.parametrize(
    "payload",
    [{}, {"secret": {}}, {"secret": None}, None, {"secret": {"secretValue": ""}}],
)
def test_extraer_falla_sin_valor(payload):
    with pytest.raises(BovedaSinSecreto):
        extraer(payload)


def test_parece_credencial_ntfy():
    assert parece_credencial_ntfy("tk_" + "a1" * 15)
    assert not parece_credencial_ntfy("st_12345678901234567890")
    assert not parece_credencial_ntfy("tk_corta")
    assert not parece_credencial_ntfy("")


def test_hay_que_aplicar_compara_valores():
    assert hay_que_aplicar(None, "tk_nueva")
    assert hay_que_aplicar("tk_vieja", "tk_nueva")
    assert not hay_que_aplicar("tk_igual", "tk_igual")
    assert not hay_que_aplicar("", "")


def test_esta_cifrada_detecta_el_sobre():
    assert esta_cifrada({"__ss_v1__": "blob"})
    assert not esta_cifrada({"token": "tk_x"})


def test_con_credencial_no_muta_el_original():
    original = {"url": "https://ntfy.rosero.one", "token": "tk_vieja"}
    nuevo = con_credencial(original, "tk_nueva")
    assert nuevo["token"] == "tk_nueva"
    assert nuevo["url"] == "https://ntfy.rosero.one"
    assert original["token"] == "tk_vieja"


def test_sin_credencial_quita_solo_la_credencial():
    assert sin_credencial({"url": "x", "token": "tk_y"}) == {"url": "x"}


def test_error_de_respuesta_reconoce_el_token_invalido():
    # Lo que devuelve Infisical cuando el service token no existe.
    cuerpo = '{"statusCode":404,"message":"Service token with ID \'abc\' not found"}'
    assert isinstance(error_de_respuesta(404, cuerpo), BovedaAuthError)


def test_error_de_respuesta_reconoce_el_secreto_ausente():
    cuerpo = '{"statusCode":404,"message":"Secret with name \'NO_EXISTE\' not found"}'
    assert isinstance(error_de_respuesta(404, cuerpo), BovedaSinSecreto)


def test_error_de_respuesta_reconoce_la_carpeta_ausente():
    cuerpo = '{"statusCode":404,"message":"Folder with path \'/NADA\' not found"}'
    error = error_de_respuesta(404, cuerpo)
    assert isinstance(error, BovedaError)
    assert not isinstance(error, (BovedaAuthError, BovedaSinSecreto))


def test_error_de_respuesta_200_no_es_error():
    assert error_de_respuesta(200, "{}") is None


def test_error_de_respuesta_otros_codigos():
    assert isinstance(error_de_respuesta(500, ""), BovedaError)
