"""
Gráfica de la prueba de registro: latencia de cada petición y memoria del backend en el tiempo.

    python pruebas/carga/graficas.py                          # redibuja resultados/ultima.png
    python pruebas/carga/graficas.py resultados/registro_X.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

AZUL, ROJO, GRIS, TINTA = "#1f5fd1", "#c62828", "#8a8f98", "#1f2328"
COLORES_RONDA = ["#1f5fd1", "#0f7b6c", "#b26a00", "#6b4fbb"]


def _titulo(resumenes: list[dict]) -> str:
    pasa = all(r["pasa"] for r in resumenes)
    r = resumenes[-1]
    rondas = f" en las {len(resumenes)} rondas" if len(resumenes) > 1 else ""
    veredicto = "PASA" if pasa else "NO PASA"
    return f"{veredicto}{rondas}: {r['cumplen_umbral']} de {r['total']} registros ({r['porcentaje']:g} %) con umbral de {r['umbral']:g} %"


def _linea_resumen(r: dict) -> str:
    m = r["memoria"]
    correos = "sin verificar" if r["correos"] is None else r["correos"]
    return (f"Ronda {r['ronda']}: {r['creadas']}/{r['total']} con 201 · mediana {r['mediana_ms']:.0f} ms · "
            f"p95 {r['p95_ms']:.0f} ms · PostgreSQL {r['en_postgres']} · correos {correos} · "
            f"memoria {m['inicial_mib']:.0f}→{m['final_mib']:.0f} MiB")


def _panel_latencia(ax, rondas) -> None:
    for n, (resumen, peticiones, _) in enumerate(rondas):
        color = COLORES_RONDA[n % len(COLORES_RONDA)]
        ok = [p for p in peticiones if p["estado"] == 201]
        malas = [p for p in peticiones if p["estado"] != 201]
        ax.scatter([p["indice"] for p in ok], [p["duracion_ms"] for p in ok], s=18, color=color,
                   label=f"Ronda {resumen['ronda']}: registro creado (201)")
        if malas:
            ax.scatter([p["indice"] for p in malas], [p["duracion_ms"] for p in malas], marker="x", s=40,
                       color=ROJO, label=f"Ronda {resumen['ronda']}: rechazado o sin respuesta")
    ultimo = rondas[-1][0]
    ax.axhline(ultimo["p95_ms"], color=GRIS, linestyle="--", linewidth=1.2, label=f"p95 de la última ronda ({ultimo['p95_ms']:.0f} ms)")
    if ultimo["latencia_max_ms"]:
        ax.axhline(ultimo["latencia_max_ms"], color=ROJO, linestyle="--", linewidth=1.5,
                   label=f"Latencia máxima aceptada ({ultimo['latencia_max_ms']:.0f} ms)")
    tope = max(p["duracion_ms"] for _, peticiones, _ in rondas for p in peticiones)
    ax.set_xlabel("Número de registro")
    ax.set_ylabel("Tiempo de respuesta (ms)")
    ax.set_ylim(0, tope * 1.45)  # deja arriba el espacio de la leyenda
    ax.grid(True, color="#e6e6e6")
    ax.legend(loc="upper center", ncol=2, fontsize=8, frameon=False)


def _panel_memoria(ax, rondas) -> None:
    for n, (resumen, _, muestras) in enumerate(rondas):
        color = COLORES_RONDA[n % len(COLORES_RONDA)]
        ax.plot([t for t, _ in muestras], [m for _, m in muestras], marker="o", markersize=3, linewidth=1.6,
                color=color, label=f"Ronda {resumen['ronda']}")
    duracion = max(r["duracion_carga_s"] for r, _, _ in rondas)
    ax.axvspan(0, duracion, color=AZUL, alpha=0.08, label="Mientras llegan los registros")
    ax.set_xlabel("Segundos desde el inicio de la carga")
    ax.set_ylabel("Memoria del backend (MiB)")
    ax.set_ylim(0, None)
    ax.grid(True, color="#e6e6e6")
    ax.legend(loc="lower right", fontsize=8, frameon=False)


def grafica_registro(rondas, ruta: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rondas = [(r, [p if isinstance(p, dict) else vars(p) for p in ps], m) for r, ps, m in rondas]
    resumenes = [r for r, _, _ in rondas]
    fig, (arriba, abajo) = plt.subplots(2, 1, figsize=(11, 8), gridspec_kw={"height_ratios": [3, 2]})
    fig.suptitle(_titulo(resumenes), fontsize=13, fontweight="bold", color=TINTA, x=0.02, ha="left")
    ultimo = resumenes[-1]
    _panel_latencia(arriba, rondas)
    arriba.set_title(f"Latencia de cada registro ({ultimo['total']} peticiones, {ultimo['concurrencia']} a la vez, "
                     "al backend principal)", fontsize=10, loc="left")
    _panel_memoria(abajo, rondas)
    memoria = ("sube con la carga y vuelve a su nivel (sin fuga)" if all(r["sin_fuga"] for r in resumenes)
               else "no vuelve a su nivel tras la carga (posible fuga)")
    abajo.set_title(f"Memoria del contenedor del backend: {memoria}", fontsize=10, loc="left")
    pie = "\n".join(_linea_resumen(r) for r in resumenes)
    fig.text(0.02, 0.01, pie, fontsize=8.5, color=TINTA, va="bottom", ha="left")
    fig.tight_layout(rect=(0, 0.04 + 0.018 * len(resumenes), 1, 0.96))
    fig.savefig(ruta, dpi=110)
    plt.close(fig)


def _desde_json(archivo: Path) -> None:
    datos = json.loads(archivo.read_text(encoding="utf-8"))
    rondas = list(zip(datos["resumenes"], datos["peticiones"], datos["muestras_memoria"]))
    destino = archivo.with_suffix(".png")
    grafica_registro(rondas, destino)
    print(f"[+] Gráfica guardada en {destino}")


if __name__ == "__main__":
    base = Path(__file__).resolve().parent / "resultados"
    _desde_json(Path(sys.argv[1]) if len(sys.argv) > 1 else base / "ultima.json")
