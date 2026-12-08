#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Exige la cabecera SPDX en el código y en los archivos de configuración propios.
set -u
falta=0
while IFS= read -r f; do
  grep -q "SPDX-License-Identifier" "$f" || { echo "sin SPDX: $f"; falta=1; }
done < <(find custom_components tests tools -type f \
           \( -name "*.py" -o -name "*.sh" \) 2>/dev/null)
for f in .github/workflows/*.yml requirements_test.txt .gitignore .editorconfig pyproject.toml; do
  [ -f "$f" ] || continue
  grep -q "SPDX-License-Identifier" "$f" || { echo "sin SPDX: $f"; falta=1; }
done
exit "$falta"
