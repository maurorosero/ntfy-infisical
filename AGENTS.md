# AGENTS.md

Guía para agentes de IA que trabajen en este repositorio. Complementa el
`README.md` (para humanos) con lo que un agente necesita para no equivocarse:
comandos, convenciones y el ciclo de desarrollo.

## Project

Integración de Home Assistant (`custom_components/ntfy_infisical`). **No publica
ni suscribe en ntfy**: lee una credencial de Infisical y la escribe en la entrada
de la integración `ntfy`, para que la rotación de esa credencial no dependa de
que alguien pegue el token a mano.

La escritura se hace en proceso con `async_update_entry`, así que la integración
**no necesita ninguna credencial de Home Assistant**.

Licencia MIT.

## Setup commands

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements_test.txt
```

Si `PYTHONPATH` apunta a otro entorno, limpialo al invocar Python:
`env -u PYTHONPATH .venv/bin/python ...`.

## Development commands

```sh
tools/check.sh                     # ruff, formato, tests, SPDX, assets y versión
python tools/make_brand.py         # regenera icon.png y logo.png
```

La validación pesada la hacen `hassfest` y la acción de HACS en el CI.

## Code style

- Python 3.12, `line-length = 100`. Lo impone `ruff` (`pyproject.toml`).
- Type hints en toda función pública, incluido `-> None`.
- `from __future__ import annotations` al inicio del módulo.
- `Mapping`/`Sequence` de `collections.abc` en firmas, no `dict`/`list`.
- `pathlib.Path` para rutas; f-strings para texto; `%s` con argumentos en logging.
- Docstrings en español, una línea de resumen y luego el detalle.

## Architecture

```
custom_components/ntfy_infisical/
  __init__.py         setup/unload, servicio `aplicar`, avisos reparables
  config_flow.py      alta y reconfiguración por interfaz (incluye el service token)
  boveda.py           URL, respuesta, forma de la credencial y decisiones — SIN Home Assistant
  sincronizacion.py   lectura con aiohttp y escritura en la entrada destino
  const.py            constantes
  manifest.json       domain y name primero, resto alfabético
  strings.json        fuente de traducciones
  translations/       en.json
  services.yaml       declaración del servicio
  brand/              icon.png y logo.png
tests/                pruebas de boveda.py con Python pelado
tools/                validación, cabeceras SPDX y generador de marca
.changes/             fragmentos de changelog
```

## Home Assistant rules

- **Siempre `async_setup_entry`**, nunca `async_setup`.
- Todo lo configurable va por **config flow**; `configuration.yaml` no es una vía
  de instalación.
- Texto de usuario en `strings.json` y `translations/`, nunca en Python.
- `manifest.json` con `domain`, `name` y el resto alfabético: `hassfest` falla si no.
- Servicios declarados en `services.yaml` y descritos en `strings.json`.
- Nunca bloquear el event loop: red con timeout y `async_get_clientsession`.

## Known pitfalls

- **El `data` de una entrada puede llegar cifrado.** Si un almacén como
  `safe_store` cifra `config_entries`, la entrada de esta integración trae
  `{"__ss_v1__": …}` y la del destino también. Por eso el manifest declara
  `after_dependencies: ["safe_store"]` y el setup reintenta con
  `ConfigEntryNotReady` en vez de fallar.
- `entry.data` es `MappingProxyType`: para modificarlo se usa `async_update_entry`
  con un `dict` nuevo, nunca asignación.
- Escribir la credencial **dispara una recarga** de la entrada destino: hay que
  esperar a que vuelva a `LOADED` y restaurar el valor anterior si no lo hace.
- Nunca comparar contra el log ni contra el valor de la bóveda para decidir si se
  aplicó: la única señal válida es el estado de la entrada.
- `hass.services.async_remove` en el unload, o el servicio queda apuntando a un
  runtime muerto.

## Development workflow

```
tema/<algo>  →  devs  →  main  →  tag vX.Y.Z
```

1. Rama de trabajo desde `devs`.
2. Cambio + fragmento en `.changes/unreleased/<algo>.md`, una línea en imperativo.
3. Commit firmado: `git commit -s -m "tipo: resumen en imperativo"`.
4. PR a `devs`; el CI tiene que quedar verde.
5. Integración a `main` cuando `devs` está estable.
6. Release: subir `version` en `manifest.json`, mover el fragmento al
   `CHANGELOG.md` y tagear `vX.Y.Z` sobre `main`.

## La documentación viaja con el cambio

Si hay un fragmento de tipo `added`, `changed`, `deprecated` o `removed`, el
mismo commit tiene que tocar `README.md`, `AGENTS.md` o
`custom_components/ntfy_infisical/strings.json`. Si de verdad no aplica, el
fragmento lleva una línea `Docs: none`.

## Definition of done

- Tests pasan y cubren la lógica nueva.
- `ruff` y el formato, limpios.
- SPDX en cada archivo tocado.
- Fragmento de changelog presente.
- Documentación actualizada o `Docs: none`.
- Si cambia la UI: `strings.json` **y** `translations/en.json`.
- CI verde en el PR.

## Constraints

- **No probar contra el Home Assistant operativo**: se usa una VM de prueba
  (`hapoc`, VM 140) o una instancia descartable.
- No escribir credenciales ni claves en archivos del repositorio.
- No añadir dependencias si alcanza con `aiohttp`, que ya viene con Home Assistant.
- Si no podés verificar algo, decilo; no lo afirmes.
