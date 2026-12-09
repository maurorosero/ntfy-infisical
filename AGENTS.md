# AGENTS.md

Guía para agentes de IA que trabajen en este repositorio. Complementa el
`README.md` (para humanos) con lo que un agente necesita para no equivocarse:
comandos, convenciones, arquitectura y el ciclo de desarrollo.

## Project

Integración de Home Assistant (`custom_components/ntfy_infisical`). **No publica
ni suscribe en ntfy**: le pide una credencial nueva a un **broker de rotación**,
la escribe en la entrada de la integración `ntfy` y confirma la rotación para que
el broker revoque la anterior.

La escritura se hace en proceso con `async_update_entry`, así que la integración
**no necesita ninguna credencial de Home Assistant**. La única credencial que
guarda es el carnet de identidad de máquina, que solo sirve para pedir la
rotación: esa identidad no tiene proyectos asignados en Infisical.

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
python tools/make_brand.py         # regenera icon.png
gitleaks detect --config .gitleaks.toml --no-banner --source .
```

La validación pesada la hacen `hassfest` y la acción de HACS en el CI.

## Code style

- Python 3.12, `line-length = 100`. Lo impone `ruff` (`pyproject.toml`).
- Type hints en toda función pública, incluido `-> None`.
- `from __future__ import annotations` al inicio del módulo.
- `pathlib.Path` para rutas; f-strings para texto; `%s` con argumentos en logging.
- Docstrings en español, una línea de resumen y luego el detalle.

## Architecture

```
custom_components/ntfy_infisical/
  __init__.py    setup/unload, temporizadores (arranque + cada 6 h), servicio
                 `rotar`, avisos reparables y el cerrojo de un intento a la vez
  config_flow.py alta y reconfiguración: broker, carnet, entrada destino y días
  broker.py      URLs, clasificación de respuestas, forma del token y fechas
                 — SIN Home Assistant, por eso es lo que prueban los tests
  rotacion.py    login, /rotar, validación contra ntfy, escritura, prueba, /confirmar
  const.py       constantes
  manifest.json  domain y name primero, resto alfabético
  strings.json   fuente de traducciones
  translations/  en.json
  services.yaml  declaración del servicio
  brand/         icon.png
tests/           pruebas de broker.py con Python pelado
tools/           validación, cabeceras SPDX y generador de marca
.changes/        fragmentos de changelog
```

`broker.py` no importa Home Assistant a propósito: ahí vive todo lo que decide, y
así se prueba con Python pelado. `rotacion.py` es la única pieza que habla con el
mundo y con `hass`.

## Home Assistant rules

- **Siempre `async_setup_entry`**, nunca `async_setup`.
- Todo lo configurable va por **config flow**; `configuration.yaml` no es una vía
  de instalación.
- Texto de usuario en `strings.json` y `translations/`, nunca en Python.
- `manifest.json` con `domain`, `name` y el resto alfabético: `hassfest` falla si no.
- Servicios declarados en `services.yaml` y descritos en `strings.json`.
- Nunca bloquear el event loop: red con timeout y `async_get_clientsession`.

## El contrato con el broker

```
POST /rotar      Authorization: Bearer <jwt de la identidad>
                 → 200 {rotacion, token, identidad, anteriores}
                 → 401 carnet rechazado · 403 identidad no autorizada
                 → 503 Infisical no respondió · 500 no pudo crear el token

POST /confirmar  {rotacion, ok:true}  → revoca los anteriores · 500 si no pudo
                 {rotacion, ok:false} → revoca el nuevo y deja todo como estaba

GET  /salud      → 200 {ok, pendientes}
```

El broker **nunca devuelve el token anterior**. Si algo falla después de pedir el
token, hay que confirmar con `ok:false` para que el broker lo revoque: dejarlo
colgado deja un token válido sin dueño hasta que caduque la rotación pendiente.

## Known pitfalls

- **El `data` de una entrada puede llegar cifrado.** Si un almacén como
  `safe_store` cifra `config_entries`, la entrada de esta integración trae
  `{"__ss_v1__": …}` y la del destino también. Por eso el manifest declara
  `after_dependencies: ["safe_store"]` y el setup reintenta con
  `ConfigEntryNotReady` en vez de fallar.
- `entry.data` es `MappingProxyType`: para modificarlo se usa `async_update_entry`
  con un `dict` nuevo, nunca asignación.
- La integración `ntfy` construye su cliente como
  `Ntfy(url, session, token=entry.data["token"])` y valida con `account()` al
  cargar: un token malo deja la entrada sin cargar. Por eso se valida **antes** de
  escribir y se restaura el anterior si no vuelve a `LOADED`.
- Un token inválido en ntfy devuelve **404**, no 401. La comprobación buena es
  `/v1/account` y esperar 200.
- Dos rotaciones a la vez dejarían dos tokens válidos: el `Runtime` se niega a
  empezar si ya hay una en curso.
- `hass.services.async_remove` en el unload, o el servicio queda apuntando a un
  runtime muerto.
- **Nada de credenciales con pinta de reales en las pruebas**: `gitleaks` corre en
  el CI con `.gitleaks.toml`, que exime `tests/`. Si se agregan valores nuevos,
  que sean evidentemente de mentira (`tk_ejemplo_…`).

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
