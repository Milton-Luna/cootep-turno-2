"""Arma la entrega de Moodle a partir de la etiqueta de los seis repositorios.

Cada repositorio de la organización lleva la misma etiqueta (v1.0.0). El script clona
cootep-turno y los cinco repositorios de código en esa etiqueta, en la misma estructura que usa
Compose (apps/), quita las carpetas .git y deja en entrega/:

- cootep-turno-<etiqueta>.zip: el código de todo el sistema en esa versión.
- COOTEP-Turno-entrega-<etiqueta>.txt: los enlaces y el commit exacto de cada repositorio.

Así el ZIP, el archivo de enlaces y GitHub corresponden a la misma versión.

Uso, desde la raíz de cootep-turno:
    python scripts/empaquetar_entrega.py                 # v1.0.0
    python scripts/empaquetar_entrega.py v1.0.0 --org COOTEP-GESTOR-TURNOS
"""

import argparse
import os
import shutil
import stat
import subprocess
import tempfile
from datetime import date
from pathlib import Path

# carpeta en apps/ (vacía para el repositorio paraguas), repositorio en GitHub y descripción
REPOSITORIOS = [
    ("", "cootep-turno", "Paraguas: infraestructura Docker, documentación, informe y scripts"),
    ("backend-principal", "backend-principal", "Backend principal · NestJS, arquitectura hexagonal"),
    ("motor-filas", "backend-motor-filas", "Motor de filas · Spring Boot, MVC"),
    ("analitica", "cootep-fastAPI", "Analítica · FastAPI, MVC"),
    ("web", "frontend", "Web · React y Vite"),
    ("movil", "mobile", "App móvil · React Native con Expo (APK)"),
]
INTEGRANTES = "Milton Ramiro Luna Chasoy · Jhan Brandon Riascos Martínez · Josse Daniel Yela Ordoñez"


def _quitar_solo_lectura(funcion, ruta, _error):
    # En Windows, los objetos de Git son de solo lectura y rmtree falla sin esto.
    os.chmod(ruta, stat.S_IWRITE)
    funcion(ruta)


def _clonar(url: str, etiqueta: str, destino: Path) -> str:
    subprocess.run(["git", "clone", "--quiet", "--depth", "1", "--branch", etiqueta, url, str(destino)], check=True)
    return subprocess.run(["git", "-C", str(destino), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()


def _quitar_git(raiz: Path) -> None:
    for ruta in sorted(raiz.rglob(".git"), key=lambda p: len(p.parts)):
        if not ruta.exists():
            continue
        if ruta.is_dir():
            shutil.rmtree(ruta, onexc=_quitar_solo_lectura)
        else:
            ruta.unlink()


def _texto_entrega(org: str, etiqueta: str, commits: list[tuple[str, str, str]], zip_nombre: str) -> str:
    lineas = [
        "COOTEP Turno · Entrega del proyecto final",
        "Programación Avanzada – Bases de Datos No Relacionales · Institución Universitaria del Putumayo",
        f"Integrantes: {INTEGRANTES}",
        f"Fecha: {date.today().isoformat()}",
        "",
        f"Organización en GitHub: https://github.com/{org}",
        f"Versión entregada: etiqueta {etiqueta} en cada repositorio (el mismo nombre en los seis).",
        f"Código en Moodle: {zip_nombre} (los seis repositorios en esa etiqueta).",
        "",
    ]
    paraguas = commits[0][0]  # el primero de REPOSITORIOS es cootep-turno, con su sufijo
    for repo, descripcion, commit in commits:
        lineas += [
            f"{repo} · {descripcion}",
            f"  Repositorio: https://github.com/{org}/{repo}",
            f"  Etiqueta:    https://github.com/{org}/{repo}/tree/{etiqueta}",
            f"  Commit:      {commit}",
            "",
        ]
    lineas += [
        "Para levantar el sistema en esta versión:",
        f"  git clone --branch {etiqueta} https://github.com/{org}/{paraguas}.git cootep-turno",
        "  cd cootep-turno",
        f"  bash scripts/clonar-repositorios.sh {etiqueta}",
        "  (luego infra/.env y los comandos de Docker del README)",
    ]
    return "\n".join(lineas) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("etiqueta", nargs="?", default="v1.0.0")
    parser.add_argument("--org", default="COOTEP-GESTOR-TURNOS")
    # Esta entrega vive en repositorios nuevos con el sufijo -2; --sufijo "" usa los originales.
    parser.add_argument("--sufijo", default="-2")
    args = parser.parse_args()

    salida = Path.cwd() / "entrega"
    salida.mkdir(exist_ok=True)
    nombre = f"cootep-turno-{args.etiqueta}"
    commits = []
    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp) / "cootep-turno"
        for carpeta, nombre_base, descripcion in REPOSITORIOS:
            repo = f"{nombre_base}{args.sufijo}"
            destino = raiz / "apps" / carpeta if carpeta else raiz
            commit = _clonar(f"https://github.com/{args.org}/{repo}.git", args.etiqueta, destino)
            commits.append((repo, descripcion, commit))
            print(f"{repo:20} {commit}")
        _quitar_git(raiz)
        archivo = shutil.make_archive(str(salida / nombre), "zip", root_dir=tmp, base_dir="cootep-turno")

    texto = salida / f"COOTEP-Turno-entrega-{args.etiqueta}.txt"
    texto.write_text(_texto_entrega(args.org, args.etiqueta, commits, Path(archivo).name), encoding="utf-8")
    print(f"Listo:\n  {archivo}\n  {texto}")


if __name__ == "__main__":
    main()
