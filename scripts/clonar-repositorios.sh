#!/usr/bin/env bash
# Clona los cinco repositorios de código en apps/ con la misma etiqueta o rama que este repositorio.
# Compose construye desde apps/ (variables RUTA_* de infra/.env.example), así que después de esto
# el sistema se levanta igual que en la entrega.
#
# Uso, desde Git Bash en la raíz de cootep-turno:
#   bash scripts/clonar-repositorios.sh                # lo último de main
#   bash scripts/clonar-repositorios.sh feat/atam      # una rama o una etiqueta
#   SUFIJO= bash scripts/clonar-repositorios.sh v1.0.0 # la primera entrega, en los repositorios originales
set -euo pipefail

VERSION="${1:-main}"
ORG="${ORG:-COOTEP-GESTOR-TURNOS}"
# Esta entrega vive en repositorios nuevos con el sufijo -2 (backend-principal-2, frontend-2...).
SUFIJO="${SUFIJO--2}"
cd "$(dirname "$0")/.."

# carpeta en apps/ : repositorio en GitHub
REPOS=(
  "backend-principal:backend-principal"
  "motor-filas:backend-motor-filas"
  "analitica:cootep-fastAPI"
  "web:frontend"
  "movil:mobile"
)

for par in "${REPOS[@]}"; do
  carpeta="apps/${par%%:*}"
  repo="${par##*:}${SUFIJO}"
  if [ -d "$carpeta/.git" ]; then
    git -C "$carpeta" fetch --quiet --tags origin
    if git -C "$carpeta" rev-parse -q --verify "refs/tags/$VERSION" >/dev/null; then
      git -C "$carpeta" checkout --quiet --detach "$VERSION"
    else
      git -C "$carpeta" checkout --quiet --detach "origin/$VERSION"
    fi
  else
    git clone --quiet --branch "$VERSION" "https://github.com/$ORG/$repo.git" "$carpeta"
  fi
  echo "$carpeta  $(git -C "$carpeta" rev-parse --short HEAD)  ($VERSION)"
done
echo "Listo. Siga con infra/.env y los comandos de Docker del README."
