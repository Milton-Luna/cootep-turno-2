#!/usr/bin/env bash
# Sube cada carpeta local a su repositorio (ya creado) en la organización de GitHub.
#
# Uso, desde Git Bash en D:\COOTEP-ARQUITECTURA-SOFTWARE:
#   ./cootep-turno/scripts/publicar-en-github.sh
# Requiere git con sesión de GitHub (la primera vez Git abre el navegador para autorizar).
set -euo pipefail

ORG="${ORG:-COOTEP-GESTOR-TURNOS}"
# Esta entrega vive en repositorios nuevos con el sufijo -2 (backend-principal-2, frontend-2...).
SUFIJO="${SUFIJO--2}"
RAIZ="$(cd "$(dirname "$0")/../.." && pwd)"

# carpeta local : repositorio en GitHub
REPOS=(
  "backend-principal:backend-principal"
  "motor-filas:backend-motor-filas"
  "analitica:cootep-fastAPI"
  "web:frontend"
  "movil:mobile"
  "cootep-turno:cootep-turno"
)

for par in "${REPOS[@]}"; do
  carpeta="${par%%:*}"
  repo="${par##*:}${SUFIJO}"
  dir="$RAIZ/$carpeta"
  [ -d "$dir" ] || { echo "No existe la carpeta $dir" >&2; exit 1; }
  echo "== $carpeta -> $ORG/$repo"
  cd "$dir"
  [ -d .git ] || git init -b main
  git add -A
  git diff --cached --quiet || git commit -m "Esqueleto inicial de $repo"
  url="https://github.com/$ORG/$repo.git"
  # Si el remoto apunta a otra organización o a otro nombre, se corrige.
  git remote get-url origin > /dev/null 2>&1 && git remote set-url origin "$url" || git remote add origin "$url"
  # Si el repositorio se creó con README o licencia, primero se une esa historia.
  if git ls-remote --exit-code --heads origin main > /dev/null 2>&1; then
    git pull --no-rebase --allow-unrelated-histories --no-edit origin main
  fi
  git push -u origin main
done

echo "Listo. Para trabajar con todo: bash cootep-turno/scripts/clonar-repositorios.sh main"
