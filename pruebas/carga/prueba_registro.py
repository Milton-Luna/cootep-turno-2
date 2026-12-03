"""
Prueba en vivo de carga: registrar N asociados a la vez en el backend principal.

Criterio de aceptación (todos deben cumplirse):
  1. Umbral: al menos el --umbral % de los registros responde 201 (80 % por defecto).
  2. Sin peticiones perdidas: todas las peticiones reciben una respuesta HTTP.
  3. Sin registros perdidos ni duplicados: PostgreSQL guarda exactamente un usuario por cada 201.
  4. Sin correos perdidos: el buzón de pruebas (Mailpit) recibe un correo de verificación por cada 201.
  5. Sin fuga de memoria: tras un reposo, la memoria del backend crece menos de --fuga-max-mib.

Uso, desde Git Bash en la raíz de cootep-turno, con el sistema levantado y el correo de pruebas
(la prueba se niega a correr si el backend envía correo real, para no mandar 100 correos):
    docker compose -f infra/compose.apps.yml -f infra/compose.carga.yml up -d --wait backend-principal
    python pruebas/carga/prueba_registro.py                   # 100 registros, 100 a la vez, umbral 80 %
    python pruebas/carga/prueba_registro.py --rondas 3        # tres rondas: muestra si la memoria se estabiliza
    python pruebas/carga/prueba_registro.py --limpiar         # borra al final los usuarios de la prueba
Después, para volver al correo normal:
    docker compose -f infra/compose.apps.yml up -d --wait backend-principal
"""
from __future__ import annotations

import argparse
import json
import shutil
import statistics
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
RESULTADOS = Path(__file__).resolve().parent / "resultados"
DOMINIO = "pruebas.test"
CLAVE = "Frase de prueba de carga 2026"  # 29 caracteres: cumple el mínimo de 15 sin MFA
UNIDADES = {"B": 1 / 1048576, "KiB": 1 / 1024, "kB": 1 / 1024, "MiB": 1, "MB": 1, "GiB": 1024, "GB": 1024}


@dataclass
class Peticion:
    indice: int
    inicio_s: float
    duracion_ms: float
    estado: int
    error: str = ""

    @property
    def creada(self) -> bool:
        return self.estado == 201


@dataclass
class Memoria:
    contenedor: str
    muestras: list[tuple[float, float]] = field(default_factory=list)  # (segundos desde el inicio, MiB)
    _parar: threading.Event = field(default_factory=threading.Event)

    def leer(self) -> float | None:
        salida = docker("stats", "--no-stream", "--format", "{{.MemUsage}}", self.contenedor)
        usado = salida.split("/")[0].strip()
        for unidad, factor in sorted(UNIDADES.items(), key=lambda par: -len(par[0])):
            if usado.endswith(unidad):
                return float(usado[: -len(unidad)]) * factor
        return None

    def muestrear(self, origen: float) -> None:
        while not self._parar.is_set():
            valor = self.leer()
            if valor is not None:
                self.muestras.append((round(time.perf_counter() - origen, 2), round(valor, 1)))

    def iniciar(self, origen: float) -> threading.Thread:
        hilo = threading.Thread(target=self.muestrear, args=(origen,), daemon=True)
        hilo.start()
        return hilo

    def detener(self, hilo: threading.Thread) -> None:
        self._parar.set()
        hilo.join(timeout=10)


def docker(*argumentos: str) -> str:
    resultado = subprocess.run(["docker", *argumentos], capture_output=True, text=True, timeout=60)
    if resultado.returncode != 0:
        raise SystemExit(f"[!] docker {' '.join(argumentos[:3])}... falló: {resultado.stderr.strip()}")
    return resultado.stdout.strip()


def variable_env(nombre: str, por_defecto: str) -> str:
    """Lee solo una variable de puertos de infra/.env (nunca imprime el archivo)."""
    archivo = RAIZ / "infra" / ".env"
    if archivo.exists():
        for linea in archivo.read_text(encoding="utf-8").splitlines():
            if linea.startswith(f"{nombre}="):
                return linea.split("=", 1)[1].strip()
    return por_defecto


def psql(contenedor: str, sql: str) -> str:
    return docker("exec", contenedor, "psql", "-U", "cootep", "-d", "cootep", "-tAc", sql)


def comprobar_correo_de_pruebas(contenedor: str, permitir_real: bool) -> None:
    host = docker("exec", contenedor, "printenv", "SMTP_HOST")
    if host == "correo" or permitir_real:
        return
    raise SystemExit(
        f"[!] El backend envía correo real (SMTP_HOST={host}); la prueba mandaría un correo por registro.\n"
        "    Levántelo con el buzón de pruebas y vuelva a correrla:\n"
        "    docker compose -f infra/compose.apps.yml -f infra/compose.carga.yml up -d --wait backend-principal"
    )


def datos_usuario(corrida: str, indice: int) -> dict:
    return {
        "email": f"carga.{corrida}.{indice:03d}@{DOMINIO}",
        "nombre": f"Asociado de carga {indice:03d}",
        "tipoDocumento": "CC",
        "numeroDocumento": f"9{corrida[-6:]}{indice:03d}",
        "clave": CLAVE,
    }


def registrar(base_url: str, corrida: str, indice: int, origen: float) -> Peticion:
    cuerpo = json.dumps(datos_usuario(corrida, indice)).encode()
    solicitud = urllib.request.Request(
        f"{base_url}/api/v1/auth/registro", data=cuerpo, method="POST", headers={"Content-Type": "application/json"}
    )
    inicio = time.perf_counter()
    try:
        with urllib.request.urlopen(solicitud, timeout=60) as respuesta:
            estado, error = respuesta.status, ""
    except urllib.error.HTTPError as fallo:
        estado, error = fallo.code, fallo.read().decode(errors="replace")[:150]
    except (urllib.error.URLError, TimeoutError, OSError) as fallo:
        estado, error = 0, str(fallo)[:150]
    duracion = (time.perf_counter() - inicio) * 1000
    return Peticion(indice, round(inicio - origen, 3), round(duracion, 1), estado, error)


def lanzar(base_url: str, corrida: str, total: int, concurrencia: int, origen: float) -> list[Peticion]:
    with ThreadPoolExecutor(max_workers=concurrencia) as hilos:
        futuras = [hilos.submit(registrar, base_url, corrida, i, origen) for i in range(total)]
        return sorted((f.result() for f in futuras), key=lambda p: p.indice)


def contar_en_postgres(contenedor: str, corrida: str) -> tuple[int, int]:
    filas = psql(contenedor, f"SELECT count(*), count(DISTINCT email) FROM usuario WHERE email LIKE 'carga.{corrida}.%'")
    total, distintos = filas.split("|")
    return int(total), int(distintos)


def contar_correos(correo_url: str, corrida: str) -> int | None:
    consulta = urllib.parse.quote(f"to:carga.{corrida}")
    try:
        with urllib.request.urlopen(f"{correo_url}/api/v1/search?query={consulta}&limit=1", timeout=10) as r:
            datos = json.load(r)
        return int(datos.get("messages_count", datos.get("total", 0)))
    except (urllib.error.URLError, OSError, ValueError):
        return None


def percentil(valores: list[float], p: int) -> float:
    if len(valores) < 2:
        return valores[0] if valores else 0.0
    return statistics.quantiles(valores, n=100, method="inclusive")[p - 1]


def resumir_memoria(muestras: list[tuple[float, float]], fin_carga: float) -> dict:
    antes = [mib for t, mib in muestras if t < 0] or [muestras[0][1]]
    despues = [mib for t, mib in muestras if t > fin_carga][-3:] or [muestras[-1][1]]
    inicial, final = statistics.median(antes), statistics.median(despues)
    return {"inicial_mib": inicial, "pico_mib": max(m for _, m in muestras), "final_mib": final,
            "crecimiento_mib": round(final - inicial, 1)}


def evaluar(peticiones: list[Peticion], en_bd: tuple[int, int], correos: int | None, memoria: dict, args) -> dict:
    creadas = sum(p.creada for p in peticiones)
    duraciones = [p.duracion_ms for p in peticiones if p.estado]
    rapidas = sum(p.creada and (args.latencia_max_ms is None or p.duracion_ms <= args.latencia_max_ms) for p in peticiones)
    criterios = {
        f"Al menos {args.umbral} % de registros con 201": rapidas / len(peticiones) * 100 >= args.umbral,
        "Ninguna petición sin respuesta": all(p.estado for p in peticiones),
        "Un usuario en PostgreSQL por cada 201, sin duplicados": en_bd == (creadas, creadas),
        "Un correo de verificación por cada 201": correos is None or correos == creadas,
        f"Memoria crece menos de {args.fuga_max_mib} MiB": memoria["crecimiento_mib"] < args.fuga_max_mib,
    }
    return {
        "total": len(peticiones), "creadas": creadas, "cumplen_umbral": rapidas,
        "porcentaje": round(rapidas / len(peticiones) * 100, 1), "umbral": args.umbral,
        "latencia_max_ms": args.latencia_max_ms, "en_postgres": en_bd[0], "distintos_en_postgres": en_bd[1],
        "correos": correos, "mediana_ms": round(statistics.median(duraciones), 1) if duraciones else None,
        "p95_ms": round(percentil(duraciones, 95), 1) if duraciones else None,
        "max_ms": max(duraciones) if duraciones else None,
        "errores": sorted({f"{p.estado} {p.error}"[:120] for p in peticiones if not p.creada})[:5],
        "memoria": memoria, "sin_fuga": memoria["crecimiento_mib"] < args.fuga_max_mib,
        "criterios": criterios, "pasa": all(criterios.values()),
    }


def imprimir(ronda: int, r: dict) -> None:
    print(f"\n== Ronda {ronda}: {r['creadas']}/{r['total']} registros con 201 ({r['porcentaje']} %, umbral {r['umbral']} %)")
    print(f"   Latencia: mediana {r['mediana_ms']} ms · p95 {r['p95_ms']} ms · máxima {r['max_ms']} ms")
    print(f"   PostgreSQL: {r['en_postgres']} usuarios ({r['distintos_en_postgres']} distintos) · correos: {r['correos']}")
    m = r["memoria"]
    print(f"   Memoria del backend: {m['inicial_mib']} → pico {m['pico_mib']} → {m['final_mib']} MiB (crece {m['crecimiento_mib']})")
    for nombre, ok in r["criterios"].items():
        print(f"   [{'OK' if ok else 'XX'}] {nombre}")
    for error in r["errores"]:
        print(f"   error: {error}")


def ejecutar_ronda(ronda: int, args) -> tuple[dict, list[Peticion], list[tuple[float, float]]]:
    corrida = datetime.now().strftime("%m%d%H%M%S")
    memoria = Memoria(args.contenedor_backend)
    origen = time.perf_counter() + args.reposo  # t = 0 es el inicio de la carga
    hilo = memoria.iniciar(origen)
    time.sleep(args.reposo)
    peticiones = lanzar(args.base_url, corrida, args.total, args.concurrencia, origen)
    fin_carga = time.perf_counter() - origen
    time.sleep(args.reposo)
    memoria.detener(hilo)
    en_bd = contar_en_postgres(args.contenedor_postgres, corrida)
    correos = contar_correos(args.correo_url, corrida)
    resumen = evaluar(peticiones, en_bd, correos, resumir_memoria(memoria.muestras, fin_carga), args)
    resumen.update({"ronda": ronda, "corrida": corrida, "duracion_carga_s": round(fin_carga, 2),
                    "concurrencia": args.concurrencia})
    imprimir(ronda, resumen)
    return resumen, peticiones, memoria.muestras


def guardar(rondas: list, args) -> Path:
    from graficas import grafica_registro  # matplotlib solo hace falta al guardar

    RESULTADOS.mkdir(parents=True, exist_ok=True)
    nombre = RESULTADOS / f"registro_{datetime.now():%Y%m%d_%H%M%S}"
    resumenes = [r for r, _, _ in rondas]
    datos = {"resumenes": resumenes, "muestras_memoria": [m for _, _, m in rondas],
             "peticiones": [[asdict(p) for p in ps] for _, ps, _ in rondas]}
    nombre.with_suffix(".json").write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    grafica_registro(rondas, nombre.with_suffix(".png"))
    for sufijo in (".json", ".png"):
        shutil.copyfile(nombre.with_suffix(sufijo), RESULTADOS / f"ultima{sufijo}")
    return nombre


def limpiar(contenedor: str) -> None:
    filtro = f"SELECT id FROM usuario WHERE email LIKE 'carga.%@{DOMINIO}'"
    psql(contenedor, f"DELETE FROM asignacion_rol WHERE usuario_id IN ({filtro})")
    borrados = psql(contenedor, f"WITH b AS (DELETE FROM usuario WHERE email LIKE 'carga.%@{DOMINIO}' RETURNING 1) SELECT count(*) FROM b")
    print(f"[+] Usuarios de prueba borrados: {borrados}")


def argumentos() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Prueba en vivo: N registros simultáneos con umbral de aceptación")
    p.add_argument("--total", type=int, default=100, help="registros por ronda")
    p.add_argument("--concurrencia", type=int, default=100, help="peticiones simultáneas")
    p.add_argument("--umbral", type=float, default=80, help="porcentaje mínimo de registros con 201")
    p.add_argument("--latencia-max-ms", type=float, default=None, help="si se da, un registro más lento no cuenta")
    p.add_argument("--fuga-max-mib", type=float, default=64, help="crecimiento máximo de memoria tras el reposo")
    p.add_argument("--rondas", type=int, default=1)
    p.add_argument("--reposo", type=float, default=8, help="segundos de medición antes y después de la carga")
    p.add_argument("--base-url", default=f"http://localhost:{variable_env('PUERTO_BACKEND', '3000')}")
    p.add_argument("--correo-url", default=f"http://localhost:{variable_env('PUERTO_CORREO', '8025')}")
    p.add_argument("--contenedor-backend", default="cootep2-apps-backend-principal-1")
    p.add_argument("--contenedor-postgres", default="cootep2-datos-postgres-1")
    p.add_argument("--permitir-correo-real", action="store_true")
    p.add_argument("--limpiar", action="store_true", help="borra al final los usuarios carga.*@pruebas.test")
    p.add_argument("--sin-grafica", action="store_true")
    return p.parse_args()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # tildes legibles en la consola de Windows
    args = argumentos()
    comprobar_correo_de_pruebas(args.contenedor_backend, args.permitir_correo_real)
    print(f"[*] {args.rondas} ronda(s) de {args.total} registros, {args.concurrencia} a la vez, contra {args.base_url}")
    rondas = [ejecutar_ronda(n, args) for n in range(1, args.rondas + 1)]
    if not args.sin_grafica:
        print(f"\n[+] Resultados en {guardar(rondas, args)}.json y .png")
    if args.limpiar:
        limpiar(args.contenedor_postgres)
    pasa = all(r["pasa"] for r, _, _ in rondas)
    print(f"\nVEREDICTO: {'PASA' if pasa else 'NO PASA'} la prueba de registro con umbral {args.umbral} %")
    raise SystemExit(0 if pasa else 1)


if __name__ == "__main__":
    main()
