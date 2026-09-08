#!/usr/bin/env python3
"""Genera el Documento de Requisitos de Adult-Trainer sobre la plantilla
oficial del ramo (`proyecto 4/FormatoDocumentoRequisitos.docx`).

POR QUÉ ESTE SCRIPT EXISTE (2026-09-08): la primera versión del documento se
rellenó desde un entorno temporal que ya no existe, así que no era
regenerable — cualquier corrección obligaba a rehacer el trabajo a mano. Este
script deja el documento reproducible: se edita el contenido acá, se ejecuta,
y sale el .docx.

QUÉ ACTUALIZA respecto de la versión del 07/09/2026:
  - Recoge el mandato real del cliente (`proyecto 4/base.pdf`), que la versión
    anterior no contemplaba: cápsulas de entrenamiento, refuerzo positivo
    ("felicitando el ejercicio bien realizado") y plan de mejora del paciente.
  - Incorpora a la persona mayor como usuaria del sistema (rol nuevo) y la
    ejecución autoguiada; antes solo existían kinesiólogo y administrador.
  - Corrige el cliente: firma Rodrigo Romo, kinesiólogo y contraparte del
    proyecto según base.pdf, en el contexto del Programa Más Adultos Mayores
    Autovalentes. La versión anterior nombraba a SENAMA como mandante.
  - Corrige el horizonte: el plan es hasta diciembre de 2026, según el
    calendario del ramo, no un plan a seis meses hasta febrero de 2027.
  - Amplía los requisitos funcionales de 15 a 22 y los no funcionales de 8 a
    10, manteniendo la numeración original para no romper la trazabilidad con
    el Modelo de Análisis, que cita esos identificadores.
  - Reformula RFN-2: el segundo factor de autenticación aplica a las cuentas
    clínicas (kinesiólogo y administrador), que acceden a datos de muchos
    pacientes, y no a la persona mayor, para quien sería una barrera de uso
    desproporcionada frente al riesgo — solo accede a lo suyo.

USO:  python generar_documento_requisitos.py
"""
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

RAIZ = Path(__file__).resolve().parent.parent
PLANTILLA = RAIZ / "proyecto 4" / "FormatoDocumentoRequisitos.docx"
SALIDA = RAIZ / "proyecto 4" / "Documento_Requisitos_AdultTrainer.docx"

# --------------------------------------------------------------------------
# Contenido del documento
#
# Vive en `contenido_requisitos.py`, compartido con el Acta de Acuerdo. Antes
# cada documento tenía su propia copia del texto y el acta quedó desfasada.
# Cualquier cambio de contenido se hace allá, una sola vez.
# --------------------------------------------------------------------------
from contenido_requisitos import (  # noqa: E402
    NOMBRE_PROYECTO, EQUIPO, CLIENTE_UNIDAD, FECHA,
    RESUMEN, CONTEXTO, PROBLEMA, SOLUCION,
    ALTO_NIVEL, FUNCIONALES, NO_FUNCIONALES, ACTA,
)

# --------------------------------------------------------------------------
# Utilidades de python-docx
# --------------------------------------------------------------------------


def limpiar_parrafo(parrafo):
    """Vacía el texto de un párrafo conservando su formato.

    BUG CORREGIDO (2026-09-07, se conserva la solución): usar `parrafo.runs`
    no basta. En esta plantilla algunos marcadores "Tabla" viven dentro de un
    elemento <w:hyperlink> (referencias cruzadas de Word), y python-docx no
    expone esos runs — el texto quedaba visible en el documento final. Se
    vacían todos los nodos <w:t> descendientes por XML directo.
    """
    for nodo in parrafo._p.iter(qn("w:t")):
        nodo.text = ""


def escribir(parrafo, texto, negrita=False, tamano=None):
    """Reemplaza el contenido de un párrafo por `texto`."""
    limpiar_parrafo(parrafo)
    if parrafo.runs:
        run = parrafo.runs[0]
        run.text = texto
    else:
        run = parrafo.add_run(texto)
    run.bold = negrita
    if tamano:
        run.font.size = Pt(tamano)
    return run


def escribir_bloques(parrafo, texto):
    """Escribe texto con saltos de párrafo en el lugar de `parrafo`."""
    bloques = texto.split("\n\n")
    escribir(parrafo, bloques[0])
    anterior = parrafo
    for bloque in bloques[1:]:
        nuevo = copiar_parrafo_despues(anterior)
        escribir(nuevo, bloque)
        anterior = nuevo
    return anterior


def copiar_parrafo_despues(parrafo):
    """Crea un párrafo nuevo, con el mismo estilo, justo después de `parrafo`."""
    from copy import deepcopy

    nuevo_xml = deepcopy(parrafo._p)
    for nodo in nuevo_xml.findall(qn("w:r")):
        nuevo_xml.remove(nodo)
    parrafo._p.addnext(nuevo_xml)
    from docx.text.paragraph import Paragraph

    nuevo = Paragraph(nuevo_xml, parrafo._parent)
    limpiar_parrafo(nuevo)
    return nuevo


def poner_bordes(tabla):
    """Dibuja los bordes de la tabla por XML.

    El estilo "Table Grid" no está definido en esta plantilla: aplicarlo no
    produce ningún efecto y tampoco lanza error, así que las tablas salían sin
    líneas. Se fijan los bordes explícitamente.
    """
    tblPr = tabla._tbl.tblPr
    bordes = OxmlElement("w:tblBorders")
    for lado in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{lado}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        bordes.append(el)
    tblPr.append(bordes)


def insertar_tabla(doc, parrafo_marcador, encabezados, filas, anchos=None):
    """Reemplaza el párrafo marcador ("Tabla") por una tabla real."""
    limpiar_parrafo(parrafo_marcador)
    tabla = doc.add_table(rows=1, cols=len(encabezados))
    poner_bordes(tabla)

    for celda, texto in zip(tabla.rows[0].cells, encabezados):
        celda.text = ""
        run = celda.paragraphs[0].add_run(texto)
        run.bold = True
        run.font.size = Pt(9)

    for fila in filas:
        celdas = tabla.add_row().cells
        for celda, texto in zip(celdas, fila):
            celda.text = ""
            run = celda.paragraphs[0].add_run(str(texto))
            run.font.size = Pt(9)

    parrafo_marcador._p.addnext(tabla._tbl)
    return tabla


# --------------------------------------------------------------------------
# Generación
# --------------------------------------------------------------------------


def main():
    doc = Document(str(PLANTILLA))
    p = doc.paragraphs

    # --- Portada -----------------------------------------------------------
    escribir(p[9], NOMBRE_PROYECTO, negrita=True)
    escribir(p[18], f"Equipo de Desarrollo: {EQUIPO}")
    escribir(p[20], f"Empresa o Unidad: {CLIENTE_UNIDAD}")
    escribir(p[30], FECHA)

    # --- Resumen -----------------------------------------------------------
    escribir(p[34] if p[34].text.strip() == "" else p[34], RESUMEN)

    # --- Definición del proyecto ------------------------------------------
    escribir_bloques(p[41], CONTEXTO)
    escribir_bloques(p[44], PROBLEMA)
    escribir_bloques(p[47], SOLUCION)

    # --- Tablas de requisitos ---------------------------------------------
    # Se buscan por texto para no depender de índices que se corren al
    # insertar párrafos nuevos en las secciones anteriores.
    marcadores = [q for q in doc.paragraphs if q.text.strip() == "Tabla"]
    if len(marcadores) < 3:
        raise SystemExit(
            f"Se esperaban 3 marcadores 'Tabla' en la plantilla, se encontraron "
            f"{len(marcadores)}. ¿Cambió la plantilla oficial?"
        )

    insertar_tabla(
        doc, marcadores[0], ["N°", "Descripción"],
        [(i, texto) for i, texto in enumerate(ALTO_NIVEL, start=1)],
    )
    insertar_tabla(
        doc, marcadores[1], ["ID", "Requisito", "Descripción"], FUNCIONALES,
    )
    insertar_tabla(
        doc, marcadores[2], ["ID", "Requisito", "Descripción"], NO_FUNCIONALES,
    )

    # --- Acta de acuerdo ---------------------------------------------------
    for q in doc.paragraphs:
        if q.text.strip().startswith("Yo __________"):
            escribir(q, ACTA)
            q.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            break
    # El párrafo "Ejemplo" de la plantilla no corresponde al documento final.
    for q in doc.paragraphs:
        if q.text.strip() == "Ejemplo":
            limpiar_parrafo(q)
            break

    doc.save(str(SALIDA))
    print(f"Documento generado: {SALIDA}")
    print(f"  Requisitos de alto nivel: {len(ALTO_NIVEL)}")
    print(f"  Requisitos funcionales:   {len(FUNCIONALES)}")
    print(f"  Requisitos no funcionales:{len(NO_FUNCIONALES)}")


if __name__ == "__main__":
    main()
