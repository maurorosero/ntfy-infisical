#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Lo mismo que corre el CI, en un comando.
#
#   tools/check.sh
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${RAIZ}"

PY=".venv/bin/python"
RUFF=".venv/bin/ruff"

echo "== ruff =="
"${RUFF}" check custom_components tests

echo "== formato =="
"${RUFF}" format --check custom_components tests

echo "== tests =="
env -u PYTHONPATH "${PY}" -m pytest -q tests

echo "== SPDX =="
tools/hooks/spdx.sh

echo "== assets =="
env -u PYTHONPATH "${PY}" tools/check_assets.py

echo "== versiones =="
"${PY}" - <<'PY'
import json, pathlib, re
raiz = pathlib.Path(".")
manifest = json.loads((raiz / "custom_components/ntfy_infisical/manifest.json").read_text())
version = manifest["version"]
assert re.fullmatch(r"\d+\.\d+\.\d+", version), version
hacs = json.loads((raiz / "hacs.json").read_text())
assert hacs["name"], "hacs.json sin name"
print(f"version {version} · manifest y hacs.json consistentes")
PY
