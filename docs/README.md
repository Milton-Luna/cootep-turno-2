# Documentación

| Carpeta o archivo | Contenido |
| --- | --- |
| `informe/` | Informe del proyecto en PDF y Word con la plantilla de la Uniputumayo, y el script que la aplica |
| `sustentacion/` | Presentación, guion de la sustentación (PDF y Word) y los scripts que los generan |
| `diagramas/` | Fuentes de los diagramas (Mermaid) |
| [Guía rápida de Swagger](swagger.md) | Cómo recorrer la API y probar consultas desde el navegador |
| `openapi/` | Contratos OpenAPI exportados de los tres backends |
| `pruebas/` | Salida de `npm test`, `mvn test` y `pytest` de la versión etiquetada |

## Exportar los contratos OpenAPI

Ejecuta estos comandos desde la raíz del repositorio en Git Bash, con el sistema levantado. Cambia el puerto `8080` por el `PUERTO_WEB` de tu `infra/.env` si usas otro.

```bash
mkdir -p docs/openapi
curl -fsS http://localhost:8080/api/docs-json -o docs/openapi/backend-principal.json
docker compose --env-file infra/.env -f infra/compose.apps.yml exec -T motor-filas wget -qO- http://127.0.0.1:8080/v3/api-docs > docs/openapi/motor-filas.json
docker compose --env-file infra/.env -f infra/compose.apps.yml exec -T analitica python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/openapi.json').read().decode())" > docs/openapi/analitica.json
```

## Pasar el informe y el guion a la plantilla de la Uniputumayo

El texto se escribe en el documento del equipo y se exporta a Word. `informe/armar_word.py` le pone
el fondo y el encabezado de `informe/plantilla-uniputumayo.docx` (logos, facultad y número de
página), la letra Georgia, la portada con integrantes y docente, el índice y las referencias con
sangría francesa; luego Word guarda el `.docx` y el `.pdf`. Necesita Windows con Microsoft Word.

```bash
pip install -r docs/informe/requirements.txt
python docs/informe/armar_word.py informe-exportado.docx docs/informe/COOTEP-Turno-Informe --titulo "INFORME DE ARQUITECTURA DE SOFTWARE" --indice
python docs/informe/armar_word.py guion-exportado.docx docs/sustentacion/COOTEP-Turno-Guion --titulo "GUION DE SUSTENTACIÓN Y DEMOSTRACIÓN EN VIVO"
```

La fecha de la portada es la del día; `--fecha 10/12/2026` la cambia.
