"""
Genera la presentación de la sustentación sobre la plantilla de la Uniputumayo.

    pip install -r docs/sustentacion/requirements.txt
    python docs/sustentacion/generar_presentacion.py

Lee los resultados de la prueba en vivo (pruebas/carga/resultados/ultima.json): si se vuelve a correr
la prueba, basta generar de nuevo la presentación para actualizar sus gráficas.
"""
from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData, XyChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_MARKER_STYLE
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
PLANTILLA = AQUI / "plantilla-uniputumayo.pptx"
SALIDA = AQUI / "COOTEP-Turno-Sustentacion.pptx"
PRUEBA = RAIZ / "pruebas" / "carga" / "resultados" / "ultima.json"
ARBOL = AQUI / "img" / "arbol-utilidad.png"

AZUL, AZUL_OSC, NARANJA = RGBColor(0x19, 0x66, 0x90), RGBColor(0x0F, 0x3F, 0x5C), RGBColor(0xFE, 0xA6, 0x21)
TINTA, GRIS, BORDE = RGBColor(0x1F, 0x29, 0x33), RGBColor(0x5B, 0x66, 0x70), RGBColor(0xC9, 0xD3, 0xDB)
TINTE_AZUL, TINTE_NAR, BLANCO = RGBColor(0xE8, 0xF1, 0xF7), RGBColor(0xFF, 0xF3, 0xDC), RGBColor(0xFF, 0xFF, 0xFF)
VERDE, ROJO = RGBColor(0x2E, 0x7D, 0x32), RGBColor(0xC6, 0x28, 0x28)
FUENTE, MONO = "Calibri", "Consolas"


# ---------- piezas de dibujo ----------

def _parrafos(tf, lineas, tam, color, negrita=False, alinear=PP_ALIGN.LEFT, fuente=FUENTE, espacio=0):
    """lineas: texto, o lista de textos / (texto, {opciones}) por párrafo."""
    lineas = [lineas] if isinstance(lineas, str) else lineas
    for n, linea in enumerate(lineas):
        texto, op = (linea, {}) if isinstance(linea, str) else linea
        p = tf.paragraphs[0] if n == 0 else tf.add_paragraph()
        p.alignment = op.get("alinear", alinear)
        p.space_after = Pt(op.get("espacio", espacio))
        r = p.add_run()
        r.text = texto
        r.font.name = op.get("fuente", fuente)
        r.font.size = Pt(op.get("tam", tam))
        r.font.bold = op.get("negrita", negrita)
        r.font.color.rgb = op.get("color", color)


def texto(slide, x, y, w, h, lineas, tam=16, color=TINTA, negrita=False, alinear=PP_ALIGN.LEFT,
          anclar=MSO_ANCHOR.TOP, fuente=FUENTE, espacio=0, margen=0.0):
    caja = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = caja.text_frame
    tf.word_wrap, tf.auto_size, tf.vertical_anchor = True, MSO_AUTO_SIZE.NONE, anclar
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(margen)
    _parrafos(tf, lineas, tam, color, negrita, alinear, fuente, espacio)
    return caja


def caja(slide, x, y, w, h, relleno=TINTE_AZUL, borde=None, lineas=None, tam=14, color=TINTA, negrita=False,
         alinear=PP_ALIGN.CENTER, forma=MSO_SHAPE.ROUNDED_RECTANGLE, punteado=False, anclar=MSO_ANCHOR.MIDDLE,
         margen=0.08, radio=0.12):
    s = slide.shapes.add_shape(forma, Inches(x), Inches(y), Inches(w), Inches(h))
    if forma == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radio
    s.shadow.inherit = False
    if relleno is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = relleno
    if borde is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = borde
        s.line.width = Pt(1.25)
        if punteado:
            s.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    tf = s.text_frame
    tf.word_wrap, tf.auto_size, tf.vertical_anchor = True, MSO_AUTO_SIZE.NONE, anclar
    tf.margin_left = tf.margin_right = Inches(margen)
    tf.margin_top = tf.margin_bottom = Inches(0.04)
    if lineas:
        _parrafos(tf, lineas, tam, color, negrita, alinear)
    return s


def _punta(linea, color, ancho):
    linea.color.rgb = color
    linea.width = Pt(ancho)
    ln = linea._get_or_add_ln()
    ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))


def flecha(slide, x1, y1, x2, y2, color=GRIS, ancho=1.5):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    _punta(c.line, color, ancho)
    return c


def circulo(slide, x, y, d, etiqueta, relleno=NARANJA, color=BLANCO, tam=14):
    return caja(slide, x, y, d, d, relleno=relleno, lineas=[(etiqueta, {"negrita": True})], tam=tam, color=color,
                forma=MSO_SHAPE.OVAL, margen=0)


def encabezado(slide, titulo, guia=None):
    texto(slide, 0.6, 1.0, 12.1, 0.65, titulo, tam=34, color=AZUL, negrita=True, anclar=MSO_ANCHOR.MIDDLE)
    if guia:
        texto(slide, 0.6, 1.66, 12.1, 0.45, guia, tam=16, color=GRIS, anclar=MSO_ANCHOR.TOP)


def numero(slide, n):
    texto(slide, 11.9, 6.82, 0.8, 0.3, str(n), tam=11, color=GRIS, alinear=PP_ALIGN.RIGHT)


def notas(slide, contenido):
    slide.notes_slide.notes_text_frame.text = contenido


def estilo_grafica(chart, tam=12):
    chart.font.name = FUENTE
    chart.font.size = Pt(tam)
    chart.font.color.rgb = GRIS
    if chart.has_legend:
        chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(tam)


def ejes(chart, titulo_valor=None, titulo_categoria=None):
    va, ca = chart.value_axis, chart.category_axis
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = RGBColor(0xE3, 0xE7, 0xEB)
    va.format.line.fill.background()
    ca.format.line.color.rgb = BORDE
    for eje, titulo in ((va, titulo_valor), (ca, titulo_categoria)):
        if titulo:
            eje.has_title = True
            eje.axis_title.text_frame.text = titulo
            run = eje.axis_title.text_frame.paragraphs[0].runs[0]
            run.font.size, run.font.bold, run.font.color.rgb = Pt(12), False, GRIS


def color_serie(serie, rgb):
    serie.format.fill.solid()
    serie.format.fill.fore_color.rgb = rgb


# ---------- diapositivas ----------

def portada(slide):
    notas(slide, "Portada institucional. Presentarse: nombre de los tres integrantes y el curso.")


def titulo_principal(slide):
    caja_titulo = slide.shapes[0]
    caja_titulo.left, caja_titulo.top, caja_titulo.width, caja_titulo.height = Inches(1.2), Inches(3.05), Inches(7.2), Inches(0.9)
    tf = caja_titulo.text_frame
    tf.clear()
    _parrafos(tf, [("COOTEP Turno", {"negrita": True})], 44, AZUL, alinear=PP_ALIGN.LEFT)
    texto(slide, 1.2, 3.95, 7.2, 0.5, "Filas virtuales para las agencias de una cooperativa", tam=20, color=TINTA)
    texto(slide, 1.2, 4.75, 7.2, 1.3, [
        ("Milton Ramiro Luna Chasoy · Jhan Brandon Riascos Martínez · Josse Daniel Yela Ordoñez", {"tam": 14}),
        ("Arquitectura de Software · Ingeniería de Sistemas · Diciembre de 2026", {"tam": 14, "color": GRIS}),
    ], espacio=6)
    notas(slide, "Una frase: COOTEP Turno permite pedir y seguir un turno desde la web o el celular, "
                 "para que el asociado no espere en la sala.")


def problema(slide, n):
    encabezado(slide, "Problema y propuesta de valor",
               "El asociado deja de esperar en la sala: pide y sigue su turno a distancia")
    caja(slide, 0.6, 2.35, 5.6, 3.15, relleno=TINTE_NAR, radio=0.06)
    texto(slide, 0.95, 2.55, 5.0, 0.45, "Hoy", tam=20, color=AZUL_OSC, negrita=True)
    texto(slide, 0.95, 3.05, 5.0, 2.3, [
        "Va a la agencia solo para pedir el turno.",
        "No sabe cuántas personas tiene delante ni cuánto tardará.",
        "Debe estar pendiente del llamado dentro de la sala.",
        "La atención preferencial depende de que alguien lo identifique.",
    ], tam=16, espacio=8)
    flecha(slide, 6.35, 3.92, 6.95, 3.92, color=NARANJA, ancho=3)
    caja(slide, 7.1, 2.35, 5.6, 3.15, relleno=TINTE_AZUL, radio=0.06)
    texto(slide, 7.45, 2.55, 5.0, 0.45, "Con COOTEP Turno", tam=20, color=AZUL_OSC, negrita=True)
    texto(slide, 7.45, 3.05, 5.0, 2.3, [
        "Pide turno desde la web o la app móvil.",
        "Ve su posición y la espera estimada en tiempo real.",
        "Confirma su presencia cuando queda próximo.",
        "Sabe a qué hora conviene ir, según el historial.",
    ], tam=16, espacio=8)
    for i, (valor, etiqueta) in enumerate((("8", "agencias simuladas"), ("4", "servicios por agencia"),
                                           ("4", "roles"), ("20", "requisitos funcionales"))):
        x, ancho = 0.6 + i * 3.05, 0.35 + 0.32 * len(valor)
        texto(slide, x, 5.7, ancho, 0.75, valor, tam=40, color=NARANJA, negrita=True, anclar=MSO_ANCHOR.MIDDLE)
        texto(slide, x + ancho + 0.1, 5.7, 2.85 - ancho, 0.75, etiqueta, tam=15, color=GRIS, anclar=MSO_ANCHOR.MIDDLE)
    numero(slide, n)
    notas(slide, "Problema real de las agencias: congestión y espera sin información. La propuesta: el turno se "
                 "pide y se sigue a distancia. Escenario simulado de 8 agencias y 4 servicios, con datos ficticios.")


def roles(slide, n):
    encabezado(slide, "Alcance por rol", "Una misma aplicación en web y móvil; cada rol ve solo lo que le corresponde")
    tarjetas = [
        ("A", "Asociado", "Pide, sigue, confirma y cancela su turno; consulta la espera y la mejor hora para ir."),
        ("F", "Funcionario", "Llama al siguiente, atiende, verifica la atención preferencial y marca ausencias."),
        ("AA", "Administrador de agencia", "Gestiona ventanillas, horarios, funcionarios y los indicadores de su agencia."),
        ("S", "Superadministrador", "Crea administradores, ajusta parámetros globales y consulta la auditoría."),
    ]
    for i, (sigla, rol, que) in enumerate(tarjetas):
        x = 0.6 + i * 3.08
        caja(slide, x, 2.45, 2.88, 3.6, relleno=TINTE_AZUL, radio=0.06)
        circulo(slide, x + 0.3, 2.75, 0.75, sigla, tam=16 if len(sigla) == 1 else 14)
        texto(slide, x + 0.3, 3.7, 2.35, 0.75, rol, tam=18, color=AZUL_OSC, negrita=True)
        texto(slide, x + 0.3, 4.45, 2.35, 1.5, que, tam=14, color=TINTA)
    texto(slide, 0.6, 6.25, 12.1, 0.45, "Seguridad: MFA obligatorio para administradores, permisos por rol y ámbito "
          "verificados en cada API, e inicio con Google (OIDC con PKCE).", tam=14, color=GRIS)
    numero(slide, n)
    notas(slide, "20 requisitos funcionales y 11 no funcionales. Lo que oculta la interfaz también lo niega el "
                 "backend: un enlace directo de otro rol responde 403.")


def arquitectura(slide, n):
    encabezado(slide, "Arquitectura: servicios y conexiones",
               "Tres backends, cinco motores de datos y dos clientes; solo el backend principal recibe a los clientes")
    # contenedores de Compose
    caja(slide, 0.55, 3.3, 12.25, 1.33, relleno=None, borde=BORDE, punteado=True, radio=0.04)
    texto(slide, 0.65, 3.33, 3.6, 0.26, "compose.apps · proyecto cootep2-apps", tam=10.5, color=GRIS)
    caja(slide, 0.55, 5.05, 12.25, 1.6, relleno=None, borde=BORDE, punteado=True, radio=0.04)
    texto(slide, 0.65, 6.33, 5.5, 0.26, "compose.datos · proyecto cootep2-datos · volúmenes propios", tam=10.5, color=GRIS)
    texto(slide, 6.5, 6.33, 6.2, 0.26, "Red interna cootep2-net: el motor y la analítica no publican puertos",
          tam=10.5, color=GRIS, alinear=PP_ALIGN.RIGHT)
    # clientes y servicios externos
    caja(slide, 2.2, 2.25, 2.6, 0.72, relleno=TINTE_NAR, borde=NARANJA,
         lineas=[("Web", {"negrita": True, "tam": 14}), ("React 19 · nginx", {"tam": 11, "color": GRIS})])
    caja(slide, 5.1, 2.25, 2.8, 0.72, relleno=TINTE_NAR, borde=NARANJA,
         lineas=[("App móvil", {"negrita": True, "tam": 14}), ("React Native · APK · SQLite", {"tam": 11, "color": GRIS})])
    caja(slide, 9.85, 2.25, 2.8, 0.45, relleno=BLANCO, borde=GRIS, punteado=True,
         lineas=[("Google · OIDC con PKCE", {"tam": 11.5})])
    caja(slide, 9.85, 2.78, 2.8, 0.45, relleno=BLANCO, borde=GRIS, punteado=True,
         lineas=[("Correo · SMTP", {"tam": 11.5})])
    # backends
    caja(slide, 0.7, 3.62, 2.8, 0.85, relleno=TINTE_AZUL, borde=AZUL,
         lineas=[("Motor de filas", {"negrita": True, "tam": 14}), ("Spring Boot 3.5 · MVC", {"tam": 11, "color": GRIS})])
    caja(slide, 4.85, 3.62, 3.65, 0.85, relleno=AZUL, color=BLANCO,
         lineas=[("Backend principal", {"negrita": True, "tam": 15, "color": BLANCO}),
                 ("NestJS 11 · hexagonal · única entrada", {"tam": 11, "color": BLANCO})])
    caja(slide, 9.85, 3.62, 2.8, 0.85, relleno=TINTE_AZUL, borde=AZUL,
         lineas=[("Analítica", {"negrita": True, "tam": 14}), ("FastAPI · MVC · carga cada 60 s", {"tam": 11, "color": GRIS})])
    # motores de datos
    motores = [("Redis", "filas (Lua), sesiones, caché"), ("PostgreSQL", "usuarios y turnos: fuente de verdad"),
               ("Cassandra", "auditoría de solo inserción"), ("MongoDB", "eventos de cada turno"),
               ("ClickHouse", "hechos para indicadores")]
    for i, (nombre, rol) in enumerate(motores):
        caja(slide, 0.67 + i * 2.45, 5.2, 2.2, 0.95, relleno=BLANCO, borde=BORDE,
             lineas=[(nombre, {"negrita": True, "tam": 13, "color": AZUL_OSC}), (rol, {"tam": 10.5, "color": GRIS})])
    # conexiones
    flecha(slide, 3.5, 2.97, 5.2, 3.62)
    flecha(slide, 6.5, 2.97, 6.5, 3.62)
    texto(slide, 1.9, 3.0, 1.75, 0.26, "REST + Socket.IO", tam=10.5, color=GRIS, alinear=PP_ALIGN.RIGHT)
    flecha(slide, 8.3, 3.62, 9.85, 2.47)
    flecha(slide, 8.45, 3.7, 9.85, 3.0)
    for x1, x2 in ((4.85, 3.5), (8.5, 9.85)):
        flecha(slide, x1, 4.2, x2, 4.2, color=AZUL, ancho=1.75)
    for x in (3.52, 8.52):
        texto(slide, x, 3.72, 1.31, 0.45, [("HTTP interno", {"tam": 10}), ("token · 2 s", {"tam": 10})],
              color=AZUL_OSC, alinear=PP_ALIGN.CENTER)
    for x1, x2 in ((5.0, 2.5), (5.7, 4.5), (6.7, 6.67), (7.9, 8.7)):
        flecha(slide, x1, 4.47, x2, 5.2)
    flecha(slide, 1.8, 4.47, 1.8, 5.2, color=AZUL, ancho=1.75)
    flecha(slide, 10.4, 4.47, 9.7, 5.2, color=AZUL, ancho=1.75)
    flecha(slide, 11.6, 4.47, 11.6, 5.2, color=AZUL, ancho=1.75)
    numero(slide, n)
    notas(slide, "Recorrido: web y móvil hablan solo con el backend principal por REST y Socket.IO. El principal "
                 "llama al motor de filas y a la analítica por HTTP interno con token de servicio y tiempo límite de "
                 "2 s. Cada motor guarda lo que mejor resuelve: PostgreSQL es la fuente de verdad, Redis las filas con "
                 "scripts Lua atómicos, MongoDB los eventos, Cassandra la auditoría y ClickHouse los indicadores. Todo "
                 "se levanta con dos archivos de Compose unidos por la red cootep2-net.")


def conexiones(slide, n):
    encabezado(slide, "Conexiones de cada servicio", "Quién habla con quién, por qué medio y para qué")
    filas = [
        ("Servicio", "Se conecta con", "Medio y seguridad", "Para qué"),
        ("Web (React 19, nginx)", "Backend principal", "REST y Socket.IO; nginx reenvía /api y /socket.io", "Paneles por rol"),
        ("App móvil (React Native)", "Backend principal · SQLite", "REST y Socket.IO; datos locales en el teléfono", "Mismas funciones; último turno sin conexión"),
        ("Backend principal", "Motor de filas · Analítica", "HTTP interno, X-Service-Token, X-Request-Id, 2 s", "Encolar y llamar; espera y recomendaciones"),
        ("Backend principal", "PostgreSQL · Redis · MongoDB · Cassandra", "Cliente propio de cada motor", "Turnos; sesiones y caché; eventos; auditoría"),
        ("Backend principal", "Google · SMTP", "OIDC con PKCE · SMTP", "Inicio federado; verificación y recuperación"),
        ("Motor de filas (Spring Boot)", "Redis", "Scripts Lua atómicos", "Filas por agencia y servicio, regla preferencial"),
        ("Analítica (FastAPI)", "MongoDB · ClickHouse", "Lectura asíncrona y HTTP", "Carga de eventos, indicadores, pronóstico"),
    ]
    anchos = (2.75, 3.0, 3.6, 2.75)
    tabla = slide.shapes.add_table(len(filas), 4, Inches(0.6), Inches(2.3), Inches(sum(anchos)), Inches(4.3)).table
    for c, ancho in enumerate(anchos):
        tabla.columns[c].width = Inches(ancho)
    for f, fila in enumerate(filas):
        for c, valor in enumerate(fila):
            celda = tabla.cell(f, c)
            celda.fill.solid()
            celda.fill.fore_color.rgb = AZUL if f == 0 else (TINTE_AZUL if f % 2 == 0 else BLANCO)
            celda.margin_left = celda.margin_right = Inches(0.08)
            celda.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = celda.text_frame
            tf.text = ""
            _parrafos(tf, valor, 12.5 if f == 0 else 12, BLANCO if f == 0 else TINTA, negrita=(f == 0 or c == 0))
    numero(slide, n)
    notas(slide, "Ningún cliente llama directo al motor de filas ni a la analítica: no publican puertos y exigen el "
                 "token de servicio. Las llamadas internas se reintentan solo si son idempotentes.")


def hexagonal(slide, n):
    encabezado(slide, "Backend principal hexagonal", "El dominio y los casos de uso no dependen de NestJS ni de las bases de datos")
    columnas = [
        (0.6, "Adaptadores de entrada", ["Controladores HTTP", "Gateway de Socket.IO", "Programadores de cierre y vencimientos"], TINTE_NAR, NARANJA),
        (9.15, "Adaptadores de salida", ["PostgreSQL y Redis", "HTTP al motor y a la analítica", "MongoDB, Cassandra y SMTP"], TINTE_NAR, NARANJA),
    ]
    for x, titulo, items, relleno, borde in columnas:
        caja(slide, x, 2.45, 3.55, 3.5, relleno=relleno, borde=borde, radio=0.06)
        texto(slide, x + 0.25, 2.6, 3.1, 0.45, titulo, tam=17, color=AZUL_OSC, negrita=True)
        for i, item in enumerate(items):
            caja(slide, x + 0.25, 3.2 + i * 0.85, 3.05, 0.65, relleno=BLANCO, borde=BORDE, lineas=[(item, {"tam": 13})])
    caja(slide, 4.45, 2.3, 4.45, 3.8, relleno=TINTE_AZUL, borde=AZUL, forma=MSO_SHAPE.HEXAGON)
    texto(slide, 4.95, 2.55, 3.45, 0.4, "Casos de uso", tam=16, color=AZUL_OSC, negrita=True, alinear=PP_ALIGN.CENTER)
    texto(slide, 4.95, 2.95, 3.45, 0.6, ["SolicitarTurno · AtenderTurno", "CerrarAgencia · ConsultarMiTurno"],
          tam=11.5, color=GRIS, alinear=PP_ALIGN.CENTER)
    caja(slide, 5.55, 3.65, 2.25, 1.55, relleno=AZUL, forma=MSO_SHAPE.HEXAGON,
         lineas=[("Dominio", {"negrita": True, "tam": 16, "color": BLANCO}), ("Turno · Fila · políticas", {"tam": 11, "color": BLANCO})])
    texto(slide, 4.95, 5.3, 3.45, 0.6, ["Puertos de salida: TurnoRepository,", "MotorFilasPort, EstimadorPort…"],
          tam=11.5, color=GRIS, alinear=PP_ALIGN.CENTER)
    flecha(slide, 4.15, 4.2, 4.85, 4.2, color=AZUL, ancho=2)
    flecha(slide, 8.5, 4.2, 9.15, 4.2, color=AZUL, ancho=2)
    texto(slide, 0.6, 6.25, 12.1, 0.45, "En las pruebas cada adaptador de salida se cambia por uno en memoria: "
          "172 pruebas unitarias corren sin bases de datos.", tam=14, color=GRIS)
    numero(slide, n)
    notas(slide, "Cada puerto de salida se enlaza con su adaptador mediante un token de NestJS. Por eso agregar un "
                 "proveedor de identidad o cambiar de base de datos toca solo un adaptador.")


def compromisos(slide, n):
    encabezado(slide, "Decisiones y sus compromisos", "Cada decisión gana un atributo de calidad y paga con otro")
    filas = [
        ("Decisión", "Qué ganamos", "Qué pagamos"),
        ("Backend principal como única entrada", "Seguridad: un solo lugar autentica y autoriza", "Si cae, nadie entra (punto único de falla)"),
        ("Arquitectura hexagonal", "Modificabilidad y pruebas sin infraestructura", "Más archivos por caso de uso"),
        ("Servicios aparte en Java y Python", "Cada carga en su mejor tecnología; fallas aisladas", "Latencia de red y consistencia entre motores"),
        ("Filas en Redis con scripts Lua", "Concurrencia sin bloqueos: 200 turnos en 728 ms", "La fila vive en memoria; depende de reconstruirla"),
        ("PostgreSQL como fuente de verdad", "Ni turnos dobles ni turnos sin fila", "Dos escrituras y compensación por solicitud"),
        ("Eventos y carga a ClickHouse", "Indicadores rápidos sin cargar el principal", "Datos con hasta 60 s de retraso"),
    ]
    anchos = (3.7, 4.2, 4.2)
    tabla = slide.shapes.add_table(len(filas), 3, Inches(0.6), Inches(2.3), Inches(sum(anchos)), Inches(4.2)).table
    for c, ancho in enumerate(anchos):
        tabla.columns[c].width = Inches(ancho)
    for f, fila in enumerate(filas):
        for c, valor in enumerate(fila):
            celda = tabla.cell(f, c)
            celda.fill.solid()
            celda.fill.fore_color.rgb = AZUL if f == 0 else (TINTE_AZUL if f % 2 == 0 else BLANCO)
            celda.vertical_anchor = MSO_ANCHOR.MIDDLE
            celda.margin_left = celda.margin_right = Inches(0.1)
            tf = celda.text_frame
            tf.text = ""
            color = BLANCO if f == 0 else (ROJO if c == 2 else TINTA)
            _parrafos(tf, valor, 14, color, negrita=(f == 0 or c == 0))
    numero(slide, n)
    notas(slide, "Si preguntan qué se descartó, alternativas para comentar: un monolito con una sola base de datos "
                 "(más simple de operar, pero sin aislar la carga de la analítica ni la concurrencia de las filas) y "
                 "bloqueos en PostgreSQL para las filas (más simple, pero con más contención con muchos turnos a la vez).")


def calidad(slide, n):
    encabezado(slide, "Calidad del código: complejidad máxima de 7",
               "Las 2.928 funciones de los cinco repositorios cumplen; al empezar, 38 superaban el límite")
    datos = CategoryChartData()
    datos.categories = ["backend-principal", "analitica", "web", "movil", "motor-filas"]
    datos.add_series("Al empezar", (25, 12, 7, 7, 5))
    datos.add_series("Ahora", (7, 7, 7, 7, 5))
    marco = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.6), Inches(2.3), Inches(7.4), Inches(4.4), datos)
    g = marco.chart
    g.has_title = True
    g.chart_title.text_frame.text = "Complejidad de la función más compleja por repositorio"
    g.chart_title.text_frame.paragraphs[0].runs[0].font.size = Pt(14)
    g.has_legend = True
    g.legend.position = XL_LEGEND_POSITION.TOP
    color_serie(g.plots[0].series[0], BORDE)
    color_serie(g.plots[0].series[1], AZUL)
    g.plots[0].has_data_labels = True
    g.plots[0].data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    g.plots[0].data_labels.font.size = Pt(12)
    g.plots[0].gap_width = 80
    ejes(g)
    estilo_grafica(g)
    for i, (valor, etiqueta, nota) in enumerate((
            ("2.928", "funciones medidas", "en los cinco repositorios"),
            ("38 → 0", "funciones con complejidad mayor a 7", "35 en el backend y 3 en la analítica"),
            ("3", "herramientas en cada repositorio", "ESLint (TypeScript), ruff (Python), Checkstyle (Java)"))):
        y = 2.35 + i * 1.45
        texto(slide, 8.4, y, 4.3, 0.6, valor, tam=34, color=NARANJA, negrita=True)
        texto(slide, 8.4, y + 0.6, 4.3, 0.75, [(etiqueta, {"negrita": True, "tam": 14, "color": TINTA}),
                                              (nota, {"tam": 12, "color": GRIS})])
    numero(slide, n)
    notas(slide, "Complejidad ciclomática (McCabe, 1976): caminos independientes de una función. Con 7 como máximo "
                 "cada función se lee de una vez y se prueba con pocos casos. La regla corre en npm run lint, "
                 "ruff check . y mvn verify.")


def tecnicas(slide, n):
    encabezado(slide, "Cómo se dividieron las funciones", "Cuatro técnicas, sin cambiar el comportamiento")
    tarjetas = [
        ("1", "Extraer pasos con nombre", "AtenderTurnoService.ejecutar (15) → turnoDeSuFila, aplicar, vuelveAFilaGeneral"),
        ("2", "Tablas en lugar de cadenas de if", "leerConfig (25) → tabla POR_DEFECTO · traducir (16) → ESTADO_POR_ERROR"),
        ("3", "Conteos parciales con nombre", "validar (25) → sumarVigentes, sumarHistorial, faltaHistorial"),
        ("4", "Un objeto con el estado del algoritmo", "simular_fila (12) → clase _Jornada · construir_hechos (10) → _Recorrido"),
    ]
    for i, (num, titulo, ejemplo) in enumerate(tarjetas):
        x, y = 0.6 + (i % 2) * 6.15, 2.35 + (i // 2) * 1.85
        caja(slide, x, y, 5.95, 1.65, relleno=TINTE_AZUL, radio=0.08)
        circulo(slide, x + 0.25, y + 0.25, 0.6, num, tam=16)
        texto(slide, x + 1.05, y + 0.22, 4.7, 0.45, titulo, tam=17, color=AZUL_OSC, negrita=True)
        texto(slide, x + 1.05, y + 0.72, 4.7, 0.85, ejemplo, tam=12.5, color=TINTA, fuente=FUENTE)
    caja(slide, 0.6, 6.1, 12.1, 0.6, relleno=TINTE_NAR, lineas=[
        ("Mismo comportamiento: 172 + 50 pruebas pasan antes y después, y la simulación da los mismos 521.397 eventos",
         {"tam": 14})], alinear=PP_ALIGN.CENTER)
    numero(slide, n)
    notas(slide, "Entre paréntesis está la complejidad que tenía la función al empezar. En la simulación se conservó "
                 "el orden de las llamadas al generador aleatorio para comparar resultado contra resultado.")


def pruebas(slide, n):
    encabezado(slide, "Pruebas automatizadas", "276 pruebas en TypeScript, Python y Java; todas pasan con Docker en marcha")
    datos = CategoryChartData()
    datos.categories = ["Motor de filas (JUnit)", "Backend: integración", "Web (Vitest)", "Analítica (pytest)", "Backend: unitarias (Jest)"]
    datos.add_series("Pruebas", (11, 11, 32, 50, 172))
    marco = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(0.6), Inches(2.3), Inches(6.9), Inches(4.4), datos)
    g = marco.chart
    g.has_legend = False
    g.has_title = False
    color_serie(g.plots[0].series[0], AZUL)
    g.plots[0].has_data_labels = True
    g.plots[0].data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    g.plots[0].data_labels.font.size = Pt(13)
    g.plots[0].gap_width = 60
    ejes(g)
    estilo_grafica(g, 13)
    destacadas = [
        ("PR-06", "200 encolamientos simultáneos: 200 números únicos en 728 ms"),
        ("PR-07", "Dos funcionarios llaman a la vez y reciben turnos distintos"),
        ("PR-15", "Dos solicitudes simultáneas del mismo asociado: una entra, la otra 409"),
        ("PR-17", "Cinco intentos fallidos de ingreso devuelven 429"),
    ]
    texto(slide, 7.9, 2.3, 4.8, 0.45, "Pruebas que cuidan la concurrencia y la seguridad", tam=16, color=AZUL_OSC, negrita=True)
    for i, (codigo, que) in enumerate(destacadas):
        y = 2.9 + i * 0.95
        caja(slide, 7.9, y, 0.95, 0.5, relleno=NARANJA, lineas=[(codigo, {"negrita": True, "tam": 12, "color": BLANCO})], radio=0.3)
        texto(slide, 9.0, y - 0.05, 3.7, 0.85, que, tam=13, color=TINTA)
    numero(slide, n)
    notas(slide, "Las de integración levantan PostgreSQL y Redis reales con Testcontainers. Última corrida: "
                 "integración del backend 11 de 11 y motor de filas 11 de 11, sin omitidas (2 de diciembre de 2026).")


def atam(slide, n):
    encabezado(slide, "Evaluación ATAM", "Cumple en concurrencia, seguridad y modificabilidad; los riesgos están en la disponibilidad")
    slide.shapes.add_picture(str(ARBOL), Inches(0.6), Inches(2.25), height=Inches(4.5))
    texto(slide, 6.5, 2.25, 6.2, 0.7, "6 de 12", tam=40, color=NARANJA, negrita=True)
    texto(slide, 6.5, 2.95, 6.2, 0.4, "escenarios terminan en riesgo", tam=16, color=GRIS)
    riesgos = [
        ("R3", "Si Redis pierde las filas, los turnos en espera no vuelven: falta reponerlos desde PostgreSQL"),
        ("R4", "El backend principal es la única entrada y no tiene réplica"),
        ("R2", "Un servicio lento, no caído, demora la consulta hasta 6 s"),
        ("R7", "Los avisos de Socket.IO no cruzan entre dos instancias del backend"),
    ]
    for i, (codigo, que) in enumerate(riesgos):
        y = 3.55 + i * 0.8
        circulo(slide, 6.5, y, 0.55, codigo, relleno=ROJO, tam=12)
        texto(slide, 7.2, y - 0.03, 5.5, 0.75, que, tam=13.5, color=TINTA, anclar=MSO_ANCHOR.MIDDLE)
    numero(slide, n)
    notas(slide, "Método ATAM del SEI (Kazman, Klein y Clements, 2000): impulsores del negocio, enfoques, árbol de "
                 "utilidad con 12 escenarios y análisis de sensibilidad, compromisos y riesgos. Los pasos 7 y 8 piden "
                 "interesados externos al equipo.")


def _prueba():
    datos = json.loads(PRUEBA.read_text(encoding="utf-8"))
    return datos["resumenes"], datos["peticiones"]


def prueba_latencia(slide, n):
    resumenes, peticiones = _prueba()
    r = resumenes[-1]
    pasa = "pasa" if all(x["pasa"] for x in resumenes) else "no pasa"
    rondas = f"{pasa} en las {len(resumenes)} rondas" if len(resumenes) > 1 else pasa
    encabezado(slide, "Prueba en vivo: 100 registros sin fugas",
               f"{r['creadas']} de {r['total']} registros aceptados con umbral de {r['umbral']:g} %; {rondas}")
    medianas = sorted(x["mediana_ms"] / 1000 for x in resumenes)
    mediana = f"{medianas[0]:.1f}" if len(medianas) == 1 else f"{medianas[0]:.1f}–{medianas[-1]:.1f}"
    datos = XyChartData()
    colores = (AZUL, RGBColor(0x0F, 0x7B, 0x6C), NARANJA, RGBColor(0x6B, 0x4F, 0xBB))
    for resumen, lista in zip(resumenes, peticiones):
        serie = datos.add_series(f"Ronda {resumen['ronda']}")
        for p in lista:
            serie.add_data_point(p["indice"], p["duracion_ms"])
    marco = slide.shapes.add_chart(XL_CHART_TYPE.XY_SCATTER, Inches(0.6), Inches(2.3), Inches(7.4), Inches(4.4), datos)
    g = marco.chart
    g.has_legend = True
    g.legend.position = XL_LEGEND_POSITION.TOP
    for i, serie in enumerate(g.plots[0].series):
        serie.marker.style = XL_MARKER_STYLE.CIRCLE
        serie.marker.size = 5
        serie.marker.format.fill.solid()
        serie.marker.format.fill.fore_color.rgb = colores[i % len(colores)]
        serie.marker.format.line.fill.background()
        serie.format.line.fill.background()
    ejes(g, "Tiempo de respuesta (ms)", "Número de registro")
    g.category_axis.has_major_gridlines = False
    g.category_axis.maximum_scale = 100
    g.category_axis.minimum_scale = 0
    estilo_grafica(g)
    criterios = [
        (f"{r['creadas']}/{r['total']}", f"respondieron 201 (umbral {r['umbral']:g} %)"),
        ("0", "peticiones sin respuesta"),
        (f"{r['en_postgres']}", "usuarios en PostgreSQL, sin duplicados"),
        (f"{r['correos']}", "correos de verificación recibidos"),
        (f"{r['memoria']['inicial_mib']:.0f}→{r['memoria']['final_mib']:.0f}", "MiB de memoria antes y después: sin fuga"),
        (f"{mediana} s".replace(".", ","), "mediana de respuesta por ronda, con 100 a la vez"),
    ]
    for i, (valor, que) in enumerate(criterios):
        y = 2.3 + i * 0.76
        texto(slide, 8.3, y, 1.85, 0.66, valor, tam=24, color=AZUL if i < 5 else NARANJA, negrita=True, anclar=MSO_ANCHOR.MIDDLE)
        texto(slide, 10.2, y, 2.5, 0.66, que, tam=13.5, color=TINTA, anclar=MSO_ANCHOR.MIDDLE)
    numero(slide, n)
    notas(slide, "Se presenta con la prueba corriendo en vivo. Mismo enfoque del taller: peticiones concurrentes, umbral "
                 "y gráfica. Cada punto es un registro. Sin fugas: ninguna petición sin respuesta, un usuario y un correo "
                 "por registro, y la memoria del backend vuelve a su nivel. La latencia sube porque cada clave se "
                 "protege con Argon2id (19 MiB y 2 pasadas) y Node.js hace 4 hashes a la vez.")


def despliegue(slide, n):
    encabezado(slide, "Despliegue reproducible", "Dos archivos de Compose levantan todo el sistema, aparte de la entrega anterior")
    pasos = [
        ("1", "Crear la red", "docker network create cootep2-net"),
        ("2", "Motores de datos", "docker compose -f infra/compose.datos.yml up -d --wait"),
        ("3", "Backends y web", "docker compose -f infra/compose.apps.yml up -d --build --wait"),
        ("4", "Abrir", "Web en http://localhost:8580 · API en http://localhost:3000/api/docs"),
    ]
    for i, (num, que, comando) in enumerate(pasos):
        y = 2.35 + i * 0.95
        circulo(slide, 0.6, y + 0.08, 0.6, num, tam=16)
        texto(slide, 1.4, y, 4.0, 0.4, que, tam=16, color=TINTA, negrita=True)
        texto(slide, 1.4, y + 0.42, 6.3, 0.45, comando, tam=12, color=AZUL_OSC, fuente=MONO)
    hechos = [
        "Proyectos cootep2-datos y cootep2-apps, con red y volúmenes propios",
        "Imágenes versión 2.0.0, multietapa y con usuario sin privilegios",
        "Healthchecks: cada servicio arranca cuando el anterior está sano",
        "Repositorios con README, .env.example y scripts de clonado",
    ]
    caja(slide, 8.05, 2.35, 4.65, 3.75, relleno=TINTE_AZUL, radio=0.06)
    texto(slide, 8.35, 2.55, 4.1, 0.45, "Lo que lo hace reproducible", tam=16, color=AZUL_OSC, negrita=True)
    texto(slide, 8.35, 3.1, 4.1, 2.9, [(f"• {h}", {}) for h in hechos], tam=13.5, color=TINTA, espacio=8)
    numero(slide, n)
    notas(slide, "La entrega anterior sigue intacta en sus propios contenedores (cootep-datos y cootep-apps). Los "
                 "volúmenes nuevos se crearon copiando una vez los datos anteriores, con todo detenido, para no "
                 "compartir archivos de base de datos entre dos contenedores.")


def limitaciones(slide, n):
    encabezado(slide, "Limitaciones y mejoras", "Lo que el sistema todavía no hace y cómo se resolvería")
    pares = [
        ("Si Redis pierde las filas, no se reconstruyen", "Reponer desde PostgreSQL al iniciar y cada 5 min"),
        ("Una sola instancia del backend principal", "Segunda instancia y salas de Socket.IO compartidas en Redis"),
        ("Un servicio lento demora hasta 6 s", "Tiempo total de 2 s por consulta, no 2 s por intento"),
        ("Registro de 100 a la vez: unos 2 s de respuesta", "Más hilos para Argon2id o una cola de registro"),
        ("Solo Google como proveedor federado", "Adaptador de Microsoft: el puerto ya existe"),
    ]
    texto(slide, 0.6, 2.3, 5.6, 0.4, "Hoy", tam=15, color=ROJO, negrita=True)
    texto(slide, 7.1, 2.3, 5.6, 0.4, "Mejora propuesta", tam=15, color=VERDE, negrita=True)
    for i, (hoy, mejora) in enumerate(pares):
        y = 2.75 + i * 0.78
        caja(slide, 0.6, y, 5.6, 0.62, relleno=BLANCO, borde=BORDE, lineas=[(hoy, {"tam": 13.5})], alinear=PP_ALIGN.LEFT, margen=0.15)
        flecha(slide, 6.3, y + 0.31, 6.95, y + 0.31, color=NARANJA, ancho=2.25)
        caja(slide, 7.1, y, 5.6, 0.62, relleno=TINTE_AZUL, lineas=[(mejora, {"tam": 13.5})], alinear=PP_ALIGN.LEFT, margen=0.15)
    numero(slide, n)
    notas(slide, "Datos simulados, sin integración con los sistemas de COOTEP, y los avisos llegan solo con la app "
                 "abierta (sin notificaciones push). Son límites del alcance, no fallas.")


def conclusiones(slide, n):
    encabezado(slide, "Conclusiones")
    tarjetas = [
        ("200 · 100", "La concurrencia está resuelta", "200 turnos a la vez sin números repetidos y 100 registros sin pérdidas"),
        ("2.928 · 276", "El código es mantenible y está probado", "Todas las funciones con complejidad de 7 o menos y 276 pruebas que pasan"),
        ("7", "Los riesgos son conocidos y tienen plan", "La evaluación ATAM los prioriza: primero la disponibilidad"),
    ]
    for i, (cifra, idea, detalle) in enumerate(tarjetas):
        x = 0.6 + i * 4.1
        caja(slide, x, 2.3, 3.85, 3.7, relleno=TINTE_AZUL if i != 1 else AZUL, radio=0.05)
        claro = i == 1
        texto(slide, x + 0.3, 2.6, 3.3, 0.9, cifra, tam=38, color=NARANJA if not claro else BLANCO, negrita=True)
        texto(slide, x + 0.3, 3.6, 3.3, 1.0, idea, tam=20, color=AZUL_OSC if not claro else BLANCO, negrita=True)
        texto(slide, x + 0.3, 4.7, 3.3, 1.2, detalle, tam=15, color=TINTA if not claro else BLANCO)
    numero(slide, n)
    notas(slide, "Cerrar con el valor: el asociado no espera en la sala y la arquitectura soporta la concurrencia real.")


def cierre(slide, n):
    texto(slide, 0.6, 2.55, 12.1, 1.2, "Gracias", tam=60, color=AZUL, negrita=True, alinear=PP_ALIGN.CENTER)
    texto(slide, 0.6, 3.75, 12.1, 0.7, "¿Preguntas?", tam=30, color=NARANJA, negrita=True, alinear=PP_ALIGN.CENTER)
    texto(slide, 0.6, 4.8, 12.1, 0.9, ["Código: github.com/COOTEP-GESTOR-TURNOS",
                                       "Milton Ramiro Luna Chasoy · Jhan Brandon Riascos Martínez · Josse Daniel Yela Ordoñez"],
          tam=15, color=GRIS, alinear=PP_ALIGN.CENTER, espacio=6)
    numero(slide, n)
    notas(slide, "Responder directo, reconocer las limitaciones y proponer la mejora concreta de la diapositiva anterior.")


# Exposición de 10 minutos (más la demostración en vivo) y, después de «Gracias», diapositivas de respaldo
# que solo se muestran si una pregunta las necesita.
CONTENIDO = [problema, arquitectura, compromisos, calidad, pruebas, atam, prueba_latencia, limitaciones, conclusiones, cierre]
RESPALDO = [roles, conexiones, hexagonal, tecnicas, despliegue]


def marca_respaldo(slide):
    caja(slide, 10.9, 0.42, 1.8, 0.42, relleno=TINTE_NAR, borde=NARANJA, radio=0.5,
         lineas=[("Respaldo", {"negrita": True, "tam": 12, "color": AZUL_OSC})])


def quitar_sobrantes(pres, cuantas: int) -> None:
    lista = pres.slides._sldIdLst
    for sld in list(lista)[cuantas:]:
        pres.part.drop_rel(sld.rId)
        lista.remove(sld)


def main() -> None:
    pres = Presentation(str(PLANTILLA))
    diapositivas = list(pres.slides)
    portada(diapositivas[0])
    titulo_principal(diapositivas[1])
    for n, (dibujar, slide) in enumerate(zip(CONTENIDO + RESPALDO, diapositivas[2:]), start=3):
        dibujar(slide, n)
        if dibujar in RESPALDO:
            marca_respaldo(slide)
    total = 2 + len(CONTENIDO) + len(RESPALDO)
    quitar_sobrantes(pres, total)
    pres.save(str(SALIDA))
    print(f"[+] {SALIDA} ({total} diapositivas: {2 + len(CONTENIDO)} para exponer y {len(RESPALDO)} de respaldo)")


if __name__ == "__main__":
    main()
