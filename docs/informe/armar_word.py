"""Pasa un documento exportado de Claude Docs (.docx) a la plantilla de la Uniputumayo.

Toma de la plantilla el fondo (logos, marca de agua y pie con la dirección), el encabezado con la
facultad y el número de página, el tamaño carta y los márgenes. Usa la letra de la plantilla
(Georgia), agrega la portada y, si se pide, un índice. Al final Word actualiza el índice y los
números de página y guarda el .docx y el .pdf.

Uso (Windows, con Microsoft Word instalado):

    pip install -r docs/informe/requirements.txt
    python docs/informe/armar_word.py exportado.docx docs/informe/COOTEP-Turno-Informe \
        --titulo "INFORME DE ARQUITECTURA DE SOFTWARE" --indice
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from lxml import etree

AQUI = Path(__file__).resolve().parent
PLANTILLA = AQUI / "plantilla-uniputumayo.docx"

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
NS = {"w": W, "r": R}
REL_ENCABEZADO = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/header"

PROYECTO = "COOTEP TURNO: SISTEMA DE GESTIÓN DE FILAS VIRTUALES"
INTEGRANTES = [
    "MILTON RAMIRO LUNA CHASOY",
    "JHAN BRANDON RIASCOS MARTÍNEZ",
    "JOSSE DANIEL YELA ORDOÑEZ",
]
DOCENTE = "ADRIAN GALINDRES"
INSTITUCION = [
    "INSTITUCIÓN UNIVERSITARIA DEL PUTUMAYO",
    "FACULTAD DE INGENIERÍA Y CIENCIAS BÁSICAS",
    "INGENIERÍA DE SISTEMAS",
    "ARQUITECTURA DE SOFTWARE",
    "MOCOA-PUTUMAYO",
]
LETRA = "Georgia"


def w(etiqueta: str) -> str:
    return f"{{{W}}}{etiqueta}"


def elemento(etiqueta: str, **atributos: str) -> etree._Element:
    nodo = etree.Element(w(etiqueta))
    for clave, valor in atributos.items():
        nodo.set(w(clave), valor)
    return nodo


def hijo(padre: etree._Element, etiqueta: str, **atributos: str) -> etree._Element:
    nodo = elemento(etiqueta, **atributos)
    padre.append(nodo)
    return nodo


# ---------------------------------------------------------------- portada e índice


def parrafo_portada(texto: str, antes: int = 0, salto: bool = False) -> etree._Element:
    """Párrafo centrado en Arial 12, como la portada de la entrega anterior."""
    p = elemento("p")
    ppr = hijo(p, "pPr")
    hijo(ppr, "spacing", before=str(antes), after="0", line="240", lineRule="auto")
    hijo(ppr, "jc", val="center")
    if texto:
        r = hijo(p, "r")
        rpr = hijo(r, "rPr")
        hijo(rpr, "rFonts", ascii="Arial", hAnsi="Arial", cs="Arial")
        hijo(rpr, "sz", val="24")
        hijo(rpr, "szCs", val="24")
        t = hijo(r, "t")
        t.text = texto
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    if salto:
        hijo(hijo(p, "r"), "br", type="page")
    return p


def portada(titulo: str, fecha: str) -> list[etree._Element]:
    bloques = [parrafo_portada(PROYECTO, antes=100), parrafo_portada(titulo)]
    bloques.append(parrafo_portada("INTEGRANTES:", antes=2200))
    bloques += [parrafo_portada(nombre) for nombre in INTEGRANTES]
    bloques.append(parrafo_portada("ENTREGADO A:", antes=1500))
    bloques.append(parrafo_portada(DOCENTE))
    bloques.append(parrafo_portada(INSTITUCION[0], antes=2800))
    bloques += [parrafo_portada(linea) for linea in INSTITUCION[1:]]
    bloques.append(parrafo_portada(fecha))
    bloques.append(parrafo_portada("", salto=True))
    return bloques


def indice() -> list[etree._Element]:
    """Título «CONTENIDO» y un campo TOC con las secciones principales (título 2)."""
    titulo = elemento("p")
    ppr = hijo(titulo, "pPr")
    hijo(ppr, "spacing", before="0", after="240")
    hijo(ppr, "jc", val="center")
    r = hijo(titulo, "r")
    rpr = hijo(r, "rPr")
    hijo(rpr, "b")
    hijo(rpr, "sz", val="26")
    hijo(r, "t").text = "CONTENIDO"

    campo = elemento("p")
    for tipo, texto in (("begin", None), ("instr", 'TOC \\o "2-2" \\h \\z \\u'), ("separate", None),
                        ("texto", "Actualice el índice con F9."), ("end", None)):
        r = hijo(campo, "r")
        if tipo == "instr":
            instr = hijo(r, "instrText")
            instr.text = f" {texto} "
            instr.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        elif tipo == "texto":
            hijo(r, "t").text = texto
        else:
            hijo(r, "fldChar", fldCharType=tipo)
    salto = elemento("p")
    hijo(hijo(salto, "r"), "br", type="page")
    return [titulo, campo, salto]


# ---------------------------------------------------------------- partes del paquete


def leer_zip(ruta: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(ruta) as z:
        return {nombre: z.read(nombre) for nombre in z.namelist() if not nombre.endswith("/")}


def xml(datos: bytes) -> etree._Element:
    return etree.fromstring(datos)


def a_bytes(raiz: etree._Element) -> bytes:
    return etree.tostring(raiz, xml_declaration=True, encoding="UTF-8", standalone=True)


def ajustar_estilos(estilos: etree._Element, plantilla: etree._Element) -> None:
    """Letra Georgia y español; títulos y tablas con los tamaños de la plantilla."""
    rpr_def = estilos.find("w:docDefaults/w:rPrDefault/w:rPr", NS)
    fuentes = rpr_def.find("w:rFonts", NS)
    for atributo in ("ascii", "hAnsi", "eastAsia", "cs"):
        fuentes.set(w(atributo), LETRA)
    idioma = rpr_def.find("w:lang", NS)
    if idioma is None:
        idioma = hijo(rpr_def, "lang")
    idioma.set(w("val"), "es-CO")

    tamanos = {"Heading1": "30", "Heading2": "26", "Heading3": "23", "Heading4": "22"}
    for estilo in estilos.findall("w:style", NS):
        sid = estilo.get(w("styleId"))
        if sid in tamanos:
            rpr = estilo.find("w:rPr", NS)
            for etiqueta in ("sz", "szCs"):
                nodo = rpr.find(f"w:{etiqueta}", NS)
                if nodo is None:
                    nodo = hijo(rpr, etiqueta)
                nodo.set(w("val"), tamanos[sid])
        if sid == "TableGrid":
            # Texto de tablas en 10 pt y sin espacio extra, como en la plantilla.
            ppr = elemento("pPr")
            hijo(ppr, "spacing", before="20", after="20", line="240", lineRule="auto")
            rpr = elemento("rPr")
            hijo(rpr, "sz", val="20")
            hijo(rpr, "szCs", val="20")
            estilo.insert(list(estilo).index(estilo.find("w:tblPr", NS)), ppr)
            estilo.insert(list(estilo).index(estilo.find("w:tblPr", NS)), rpr)
            # Bordes gris claro y fila de títulos en negrita, como las tablas de la plantilla.
            for borde in estilo.find("w:tblPr/w:tblBorders", NS):
                borde.set(w("color"), "BFBFBF")
            primera = hijo(estilo, "tblStylePr", type="firstRow")
            hijo(hijo(primera, "rPr"), "b")
        if sid == "Code":
            espacio = estilo.find("w:pPr/w:spacing", NS)
            espacio.set(w("before"), "80")
            espacio.set(w("after"), "160")

    # El encabezado de la plantilla usa los estilos «Encabezado» y «Encabezado Car».
    existentes = {e.get(w("styleId")) for e in estilos.findall("w:style", NS)}
    for estilo in plantilla.findall("w:style", NS):
        if estilo.get(w("styleId")) in {"Encabezado", "EncabezadoCar"} - existentes:
            nuevo = copy.deepcopy(estilo)
            for basado in nuevo.findall("w:basedOn", NS):
                if basado.get(w("val")) == "Fuentedeprrafopredeter":
                    nuevo.remove(basado)
            estilos.append(nuevo)


def poner(ppr: etree._Element, nodo: etree._Element, antes_de: tuple[str, ...]) -> None:
    """Agrega `nodo` a pPr respetando el orden que exige Word."""
    for etiqueta in antes_de:
        siguiente = ppr.find(f"w:{etiqueta}", NS)
        if siguiente is not None:
            siguiente.addprevious(nodo)
            return
    ppr.append(nodo)


def propiedades(p: etree._Element) -> etree._Element:
    ppr = p.find("w:pPr", NS)
    if ppr is None:
        ppr = elemento("pPr")
        p.insert(0, ppr)
    return ppr


def justificar(cuerpo: etree._Element) -> None:
    """Texto justificado fuera de las tablas, como el cuerpo de la plantilla.

    Los párrafos con código en línea quedan alineados a la izquierda: justificados, los nombres
    largos de archivos y comandos abren huecos grandes entre palabras.
    """
    for p in cuerpo.iter(w("p")):
        if any(a.tag == w("tc") for a in p.iterancestors()):
            continue
        ppr = propiedades(p)
        estilo = ppr.find("w:pStyle", NS)
        if estilo is not None and estilo.get(w("val")) not in {"ListParagraph"}:
            continue
        if p.find(".//w:rStyle[@w:val='CodeChar']", NS) is not None or p.find(f"{{{M}}}oMathPara") is not None:
            continue
        if "http" in "".join(p.itertext()):  # referencias y enlaces: la dirección no se puede partir
            continue
        if ppr.find("w:jc", NS) is None and p.find(".//w:drawing", NS) is None:
            poner(ppr, elemento("jc", val="both"), ("textDirection", "textAlignment", "outlineLvl", "rPr", "sectPr"))


# ---------------------------------------------------------------- fórmulas

M = "http://schemas.openxmlformats.org/officeDocument/2006/math"


def m(etiqueta: str, *hijos: etree._Element, **atributos: str) -> etree._Element:
    nodo = etree.Element(f"{{{M}}}{etiqueta}")
    for clave, valor in atributos.items():
        nodo.set(f"{{{M}}}{clave}", valor)
    nodo.extend(hijos)
    return nodo


def mr(texto: str, recto: bool = False) -> etree._Element:
    """Texto de la fórmula; recto = sin cursiva (palabras y nombres de funciones)."""
    r = m("r")
    if recto:
        r.append(m("rPr", m("sty", val="p")))
    t = m("t")
    t.text = texto
    r.append(t)
    return r


def sub(base: str, indice: str) -> etree._Element:
    return m("sSub", m("e", mr(base)), m("sub", mr(indice, recto=True)))


def funcion(nombre: str, *argumento: etree._Element) -> etree._Element:
    return m("func", m("fName", mr(nombre, recto=True)), m("e", m("d", m("e", *argumento))))


def piso(*contenido: etree._Element) -> etree._Element:
    return m("d", m("dPr", m("begChr", val="⌊"), m("endChr", val="⌋")), m("e", *contenido))


def fraccion(numerador: list, denominador: list) -> etree._Element:
    return m("f", m("num", *numerador), m("den", *denominador))


def barra(letra: str) -> etree._Element:
    return m("bar", m("barPr", m("pos", val="top")), m("e", mr(letra)))


# Las fórmulas del informe vienen como bloques LaTeX; Word las muestra como código. Aquí se
# reescriben como ecuaciones de Word. Si el texto del informe cambia, el bloque queda como código.
FORMULAS = {
    r"n_{\text{general}} = g + \min\big(P,\; K\,(g+1)\big) \qquad n_{\text{preferencial}} = r + \min\big(G,\; \lfloor r / K \rfloor\big)":
        lambda: [[sub("n", "general"), mr("=g+"), funcion("min", mr("P, K(g+1)"))],
                 [sub("n", "preferencial"), mr("=r+"), funcion("min", mr("G, "), piso(mr("r/K")))]],
    r"\text{espera} \approx \frac{n \cdot \bar{t}}{v\,(1-p)}":
        lambda: [[mr("espera", recto=True), mr("≈"),
                  fraccion([mr("n·"), barra("t")], [mr("v(1−p)")])]],
}


def reemplazar_formulas(cuerpo: etree._Element) -> None:
    for p in list(cuerpo.findall("w:p", NS)):
        estilo = p.find("w:pPr/w:pStyle", NS)
        if estilo is None or estilo.get(w("val")) != "Code":
            continue
        texto = "".join(p.itertext()).strip()
        if texto not in FORMULAS:
            continue
        lineas = FORMULAS[texto]()
        for i, linea in enumerate(lineas):
            # Una ecuación por párrafo: así cada una queda en su propia línea, centrada.
            nuevo = elemento("p")
            ppr = hijo(nuevo, "pPr")
            hijo(ppr, "spacing", before="120" if i == 0 else "60",
                 after="160" if i == len(lineas) - 1 else "60")
            nuevo.append(m("oMathPara", m("oMathParaPr", m("jc", val="center")), m("oMath", *linea)))
            p.addprevious(nuevo)
        cuerpo.remove(p)


def letras_con_barra(cuerpo: etree._Element) -> None:
    """Georgia no dibuja la barra de «t̄»: esa letra pasa a Cambria Math, el resto del texto no cambia."""
    for t in list(cuerpo.iter(w("t"))):
        texto = t.text or ""
        if "̄" not in texto:
            continue
        r = t.getparent()
        partes, actual, i = [], "", 0
        while i < len(texto):
            if i + 1 < len(texto) and texto[i + 1] == "̄":
                partes += [(actual, False), (texto[i:i + 2], True)]
                actual, i = "", i + 2
            else:
                actual, i = actual + texto[i], i + 1
        partes.append((actual, False))
        for trozo, especial in partes:
            if not trozo:
                continue
            nuevo = copy.deepcopy(r)
            for viejo in nuevo.findall("w:t", NS):
                nuevo.remove(viejo)
            if especial:
                rpr = nuevo.find("w:rPr", NS)
                if rpr is None:
                    rpr = elemento("rPr")
                    nuevo.insert(0, rpr)
                fuentes = rpr.find("w:rFonts", NS)
                if fuentes is None:
                    fuentes = elemento("rFonts")
                    rpr.insert(0, fuentes)
                for atributo in ("ascii", "hAnsi", "cs"):
                    fuentes.set(w(atributo), "Cambria Math")
            nt = hijo(nuevo, "t")
            nt.text = trozo
            nt.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            r.addprevious(nuevo)
        r.getparent().remove(r)


WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"


def ajustar_imagenes(cuerpo: etree._Element) -> None:
    """Imágenes centradas; las capturas de pantalla (1366 × 900) a 4,8 pulgadas de ancho para que
    quepan dos por página en lugar de una."""
    for dibujo in cuerpo.iter(f"{{{WP}}}inline"):
        extension = dibujo.find(f"{{{WP}}}extent")
        ancho, alto = int(extension.get("cx")), int(extension.get("cy"))
        if ancho > 4_400_000 and 1.45 < ancho / alto < 1.6:
            factor = 4_389_120 / ancho  # 4,8 pulgadas
            for nodo in (extension, *dibujo.iter(f"{{{A}}}ext")):
                if nodo.get("cx") is not None:
                    nodo.set("cx", str(round(int(nodo.get("cx")) * factor)))
                    nodo.set("cy", str(round(int(nodo.get("cy")) * factor)))
        p = next(a for a in dibujo.iterancestors() if a.tag == w("p"))
        ppr = propiedades(p)
        if ppr.find("w:jc", NS) is None:
            poner(ppr, elemento("jc", val="center"), ("textDirection", "textAlignment", "outlineLvl", "rPr", "sectPr"))


def casillas(cuerpo: etree._Element) -> None:
    """Las listas de verificación traen viñeta y casilla (☐); se deja solo la casilla."""
    for p in cuerpo.iter(w("p")):
        texto = "".join(p.itertext()).lstrip()
        numeracion = p.find("w:pPr/w:numPr", NS)
        if numeracion is not None and texto[:1] in {"☐", "☑", "☒"}:
            ppr = numeracion.getparent()
            ppr.remove(numeracion)
            sangria = ppr.find("w:ind", NS)
            if sangria is None:
                sangria = elemento("ind")
                poner(ppr, sangria, ("contextualSpacing", "mirrorIndents", "suppressOverlap", "jc",
                                     "textDirection", "textAlignment", "outlineLvl", "rPr", "sectPr"))
            sangria.set(w("left"), "360")
            sangria.set(w("hanging"), "0")


def referencias_apa(cuerpo: etree._Element) -> None:
    """APA 7: referencias sin viñetas y con sangría francesa (el informe lo pide al pasarlo a Word)."""
    titulos = [p for p in cuerpo.findall("w:p", NS)
               if "".join(p.itertext()).strip() == "Referencias"
               and p.find("w:pPr/w:pStyle", NS) is not None]
    if not titulos:
        return
    nodo = titulos[0].getnext()
    while nodo is not None and nodo.tag == w("p"):
        for t in nodo.iter(w("t")):
            if t.text and "; al pasar el informe a Word, aplicar sangría francesa" in t.text:
                t.text = t.text.replace("; al pasar el informe a Word, aplicar sangría francesa", "")
        numeracion = nodo.find("w:pPr/w:numPr", NS)
        if numeracion is not None:
            ppr = numeracion.getparent()
            ppr.remove(numeracion)
            for viejo in ppr.findall("w:ind", NS):
                ppr.remove(viejo)
            poner(ppr, elemento("ind", left="720", hanging="720"),
                  ("contextualSpacing", "mirrorIndents", "suppressOverlap", "jc", "textDirection",
                   "textAlignment", "outlineLvl", "rPr", "sectPr"))
            for viejo in ppr.findall("w:contextualSpacing", NS):
                ppr.remove(viejo)
        nodo = nodo.getnext()


def separar_de_tablas(cuerpo: etree._Element) -> None:
    """Deja aire entre una tabla y el párrafo que la sigue."""
    for tabla in cuerpo.findall("w:tbl", NS):
        siguiente = tabla.getnext()
        if siguiente is None or siguiente.tag != w("p"):
            continue
        ppr = propiedades(siguiente)
        espacio = ppr.find("w:spacing", NS)
        if espacio is None:
            espacio = elemento("spacing")
            poner(ppr, espacio, ("ind", "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc",
                                 "textDirection", "textAlignment", "outlineLvl", "rPr", "sectPr"))
        if int(espacio.get(w("before"), "0")) < 200:
            espacio.set(w("before"), "200")


def quitar_titulo(cuerpo: etree._Element) -> None:
    """La portada reemplaza el título del documento y la línea de fecha que lo sigue."""
    primeros = [n for n in cuerpo if n.tag == w("p")][:2]
    titulo = primeros[0]
    estilo = titulo.find("w:pPr/w:pStyle", NS)
    if estilo is None or estilo.get(w("val")) != "Heading1":
        return
    cuerpo.remove(titulo)
    siguiente = primeros[1]
    texto = "".join(siguiente.itertext())
    if siguiente.find("w:pPr/w:pStyle", NS) is None and len(texto) < 80:
        cuerpo.remove(siguiente)


def armar(exportado: Path, salida: Path, titulo: str, fecha: str, con_indice: bool) -> Path:
    doc = leer_zip(exportado)
    plantilla = leer_zip(PLANTILLA)

    # Fondo y encabezado de la plantilla.
    doc["word/header1.xml"] = plantilla["word/header1.xml"]
    rels_cab = plantilla["word/_rels/header1.xml.rels"].replace(
        b"media/image1.jpg", b"media/fondo-uniputumayo.jpg")
    doc["word/_rels/header1.xml.rels"] = rels_cab
    doc["word/media/fondo-uniputumayo.jpg"] = plantilla["word/media/image1.jpg"]

    tipos = xml(doc["[Content_Types].xml"])
    if not any(d.get("Extension") == "jpg" for d in tipos.findall(f"{{{CT}}}Default")):
        etree.SubElement(tipos, f"{{{CT}}}Default", Extension="jpg", ContentType="image/jpeg")
    etree.SubElement(tipos, f"{{{CT}}}Override", PartName="/word/header1.xml",
                     ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml")
    doc["[Content_Types].xml"] = a_bytes(tipos)

    rels = xml(doc["word/_rels/document.xml.rels"])
    etree.SubElement(rels, f"{{{PKG}}}Relationship", Id="rIdEncabezado", Type=REL_ENCABEZADO,
                     Target="header1.xml")
    doc["word/_rels/document.xml.rels"] = a_bytes(rels)

    estilos = xml(doc["word/styles.xml"])
    ajustar_estilos(estilos, xml(plantilla["word/styles.xml"]))
    doc["word/styles.xml"] = a_bytes(estilos)

    documento = xml(doc["word/document.xml"])
    cuerpo = documento.find("w:body", NS)
    quitar_titulo(cuerpo)
    reemplazar_formulas(cuerpo)
    letras_con_barra(cuerpo)
    ajustar_imagenes(cuerpo)
    casillas(cuerpo)
    referencias_apa(cuerpo)
    justificar(cuerpo)
    separar_de_tablas(cuerpo)
    inicio = portada(titulo, fecha) + (indice() if con_indice else [])
    for posicion, bloque in enumerate(inicio):
        cuerpo.insert(posicion, bloque)

    # Página carta, márgenes y encabezado de la plantilla.
    seccion_plantilla = xml(plantilla["word/document.xml"]).find("w:body/w:sectPr", NS)
    seccion = cuerpo.find("w:sectPr", NS)
    cuerpo.remove(seccion)
    nueva = elemento("sectPr")
    hijo(nueva, "headerReference", type="default").set(f"{{{R}}}id", "rIdEncabezado")
    for etiqueta in ("pgSz", "pgMar", "cols", "docGrid"):
        nodo = seccion_plantilla.find(f"w:{etiqueta}", NS)
        if nodo is not None:
            nueva.append(copy.deepcopy(nodo))
    cuerpo.append(nueva)
    doc["word/document.xml"] = a_bytes(documento)

    intermedio = Path(tempfile.mkdtemp()) / (salida.name + ".docx")
    with zipfile.ZipFile(intermedio, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, datos in doc.items():
            z.writestr(nombre, datos)
    return intermedio


GUARDAR_CON_WORD = r"""
param([string]$Entrada, [string]$Docx, [string]$Pdf)
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
  $d = $word.Documents.Open($Entrada)
  foreach ($t in $d.TablesOfContents) { $t.Update() }
  $d.Fields.Update() | Out-Null
  $d.Repaginate()
  foreach ($t in $d.TablesOfContents) { $t.UpdatePageNumbers() }
  $d.SaveAs2($Docx, 16)
  $d.ExportAsFixedFormat($Pdf, 17)
  "Páginas: " + $d.ComputeStatistics(2)
  $d.Close(0)
} finally { $word.Quit() }
"""


def guardar_con_word(intermedio: Path, salida: Path) -> None:
    script = intermedio.parent / "guardar.ps1"
    script.write_text(GUARDAR_CON_WORD, encoding="utf-8-sig")
    docx, pdf = salida.with_suffix(".docx"), salida.with_suffix(".pdf")
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
                    str(intermedio), str(docx.resolve()), str(pdf.resolve())], check=True)
    shutil.rmtree(intermedio.parent, ignore_errors=True)
    print(f"Listo: {docx} y {pdf}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("exportado", type=Path, help=".docx exportado de Claude Docs")
    args.add_argument("salida", type=Path, help="ruta de salida sin extensión")
    args.add_argument("--titulo", required=True, help="segunda línea del título en la portada")
    args.add_argument("--fecha", default=dt.date.today().strftime("%d/%m/%Y"))
    args.add_argument("--indice", action="store_true", help="agrega el índice de secciones")
    a = args.parse_args()
    intermedio = armar(a.exportado, a.salida, a.titulo, a.fecha, a.indice)
    guardar_con_word(intermedio, a.salida)


if __name__ == "__main__":
    main()
