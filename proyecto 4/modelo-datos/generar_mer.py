# -*- coding: utf-8 -*-
"""Genera el MER de Adult-Trainer (Proyecto 4) en .drawio, .dbml, .sql y .mmd
desde una unica fuente de verdad."""
import html, os

OUT = os.path.dirname(os.path.abspath(__file__))

# (nombre, pk?, fk-> "Tabla.col" o None, tipo, nota)
def C(n, t, pk=False, fk=None, nn=True, nota=""):
    return dict(n=n, t=t, pk=pk, fk=fk, nn=nn, nota=nota)

TABLAS = [
 ("Usuarios", "Cuentas del sistema (RF-1, RF-13, RFN-1, RFN-2)", "col0", [
    C("id","bigserial",pk=True),
    C("username","varchar(60)",nota="unico"),
    C("password_hash","varchar(255)",nota="RFN-1: nunca texto plano"),
    C("rol","varchar(20)",nota="Administrador|Kinesiologo|PersonaMayor"),
    C("nombre_completo","varchar(120)"),
    C("email","varchar(120)",nn=False),
    C("mfa_habilitado","boolean",nota="RFN-2: solo rol clinico"),
    C("mfa_secret","varchar(64)",nn=False),
    C("activo","boolean",nota="RF-13: baja logica"),
    C("fecha_creacion","timestamptz"),
 ]),
 ("Bitacora", "Trazabilidad de cambios (RFN-7)", "col0", [
    C("id","bigserial",pk=True),
    C("fk_id_usuario","bigint",fk="Usuarios.id",nn=False),
    C("fecha_hora","timestamptz"),
    C("accion","varchar(30)"),
    C("entidad","varchar(40)"),
    C("id_entidad","bigint",nn=False),
    C("detalle","text",nn=False),
 ]),
 ("Reportes", "Exportacion de progreso (RF-12)", "col0", [
    C("id","bigserial",pk=True),
    C("fk_id_paciente","bigint",fk="Pacientes.id_paciente"),
    C("fk_id_usuario_genera","bigint",fk="Usuarios.id"),
    C("fecha_generacion","timestamptz"),
    C("rango_desde","date"),
    C("rango_hasta","date"),
    C("formato","varchar(10)",nota="PDF|CSV"),
    C("ruta_archivo","text",nn=False),
 ]),

 ("Pacientes", "Ficha clinica (RF-2)", "col1", [
    C("id_paciente","bigserial",pk=True),
    C("fk_id_kinesiologo","bigint",fk="Usuarios.id",nota="kinesiologo tratante"),
    C("fk_id_usuario","bigint",fk="Usuarios.id",nn=False,nota="RF-18: cuenta de la persona mayor"),
    C("nombre_completo","varchar(120)"),
    C("rut","varchar(12)",nn=False),
    C("fecha_nacimiento","date",nn=False),
    C("genero","varchar(20)",nn=False),
    C("peso","numeric(5,2)",nn=False),
    C("estatura","numeric(3,2)",nn=False),
    C("telefono_contacto","varchar(20)",nn=False),
    C("fecha_registro","timestamptz"),
 ]),
 ("PacienteLimitacion", "N:M paciente-limitacion (RF-3)", "col1", [
    C("fk_id_paciente","bigint",pk=True,fk="Pacientes.id_paciente"),
    C("fk_id_limitacion","bigint",pk=True,fk="Limitaciones.id"),
    C("observacion","text",nn=False),
    C("fecha_registro","date"),
 ]),
 ("Limitaciones", "Catalogo ampliable (RF-3)", "col1", [
    C("id","bigserial",pk=True),
    C("nombre","varchar(80)",nota="unico"),
    C("descripcion","text",nn=False),
    C("activo","boolean"),
 ]),
 ("EjercicioLimitacion", "Aptitud ejercicio/limitacion (RF-14)", "col1", [
    C("fk_id_ejercicio","bigint",pk=True,fk="Ejercicios.id"),
    C("fk_id_limitacion","bigint",pk=True,fk="Limitaciones.id"),
    C("apto","boolean",nota="false = advertir al prescribir"),
    C("motivo","text",nn=False),
 ]),

 ("Ejercicios", "Biblioteca categorizada (RF-4)", "col2", [
    C("id","bigserial",pk=True),
    C("fk_id_usuario","bigint",fk="Usuarios.id",nn=False,nota="quien lo dio de alta"),
    C("nombre","varchar(120)"),
    C("categoria","varchar(20)",nota="movilidad|fortalecimiento|equilibrio|flexibilidad"),
    C("tipo","varchar(40)",nn=False),
    C("dificultad","varchar(20)",nn=False),
    C("equipamiento","varchar(60)",nn=False),
    C("grupo_muscular","varchar(60)",nn=False),
    C("descripcion","text",nn=False),
    C("link_video","text",nn=False),
    C("clave_motor_vision","varchar(40)",nn=False,nota="RF-6: enlaza con el motor CV"),
    C("activo","boolean"),
 ]),
 ("Rutinas", "Rutina del paciente (RF-5)", "col2", [
    C("id","bigserial",pk=True),
    C("fk_id_paciente","bigint",fk="Pacientes.id_paciente"),
    C("titulo","varchar(120)"),
    C("objetivo","text",nn=False),
    C("duracion","varchar(40)",nn=False),
    C("notas","text",nn=False),
 ]),
 ("RutinaEjercicio", "Cierra la brecha: rutinas vacias (RF-5)", "col2", [
    C("id","bigserial",pk=True),
    C("fk_id_rutina","bigint",fk="Rutinas.id"),
    C("fk_id_ejercicio","bigint",fk="Ejercicios.id"),
    C("orden","integer"),
    C("series","integer",nn=False),
    C("repeticiones","integer",nn=False),
 ]),

 ("Capsulas", "Cabecera de la capsula (RF-16)", "col3", [
    C("id","bigserial",pk=True),
    C("fk_id_kinesiologo","bigint",fk="Usuarios.id"),
    C("nombre","varchar(120)"),
    C("objetivo","text",nn=False),
    C("descripcion","text",nn=False),
    C("es_plantilla","boolean",nota="RF-17: reutilizable"),
    C("fecha_creacion","timestamptz"),
    C("activo","boolean"),
 ]),
 ("CapsulaEjercicio", "Secuencia ordenada (RF-16)", "col3", [
    C("id","bigserial",pk=True),
    C("fk_id_capsula","bigint",fk="Capsulas.id"),
    C("fk_id_ejercicio","bigint",fk="Ejercicios.id"),
    C("orden","integer"),
    C("series","integer"),
    C("repeticiones_objetivo","integer"),
    C("descanso_segundos","integer"),
 ]),
 ("AsignacionesCapsula", "Capsula vigente del paciente (RF-17, RF-18)", "col3", [
    C("id","bigserial",pk=True),
    C("fk_id_capsula","bigint",fk="Capsulas.id"),
    C("fk_id_paciente","bigint",fk="Pacientes.id_paciente"),
    C("fk_id_kinesiologo","bigint",fk="Usuarios.id"),
    C("fecha_inicio","date"),
    C("fecha_termino","date",nn=False),
    C("frecuencia_semanal","integer"),
    C("estado","varchar(20)",nota="vigente|finalizada|suspendida"),
    C("notas","text",nn=False),
 ]),
 ("Observaciones", "Plan de mejora (RF-22)", "col3", [
    C("id","bigserial",pk=True),
    C("fk_id_paciente","bigint",fk="Pacientes.id_paciente"),
    C("fk_id_kinesiologo","bigint",fk="Usuarios.id"),
    C("fk_id_asignacion","bigint",fk="AsignacionesCapsula.id",nn=False),
    C("fecha","timestamptz"),
    C("tipo","varchar(20)",nota="observacion|ajuste_plan"),
    C("texto","text"),
 ]),

 ("Sesiones", "Sesion ejecutada (RF-10, RF-19)", "col4", [
    C("id","bigserial",pk=True),
    C("fk_id_paciente","bigint",fk="Pacientes.id_paciente"),
    C("fk_id_asignacion","bigint",fk="AsignacionesCapsula.id",nn=False),
    C("fk_id_rutina","bigint",fk="Rutinas.id",nn=False),
    C("modo","varchar(15)",nota="supervisado|autoguiado"),
    C("fecha_hora_inicio","timestamptz"),
    C("fecha_hora_fin","timestamptz",nn=False),
    C("estado","varchar(20)",nota="completada|interrumpida"),
    C("objetivo","text",nn=False),
    C("evaluacion","text",nn=False),
    C("comentarios","text",nn=False),
 ]),
 ("Registros", "Metricas por serie (RF-7, RF-10)", "col4", [
    C("id","bigserial",pk=True),
    C("fk_id_sesion","bigint",fk="Sesiones.id"),
    C("fk_id_ejercicio","bigint",fk="Ejercicios.id"),
    C("fk_id_capsula_ejercicio","bigint",fk="CapsulaEjercicio.id",nn=False),
    C("serie","integer"),
    C("repeticiones_objetivo","integer",nn=False),
    C("repeticiones_realizadas","integer"),
    C("repeticiones_validas","integer",nn=False),
    C("angulo_min","numeric(5,2)",nn=False),
    C("angulo_max","numeric(5,2)",nn=False),
    C("rango_movimiento","numeric(5,2)",nn=False),
    C("velocidad_media","numeric(6,3)",nn=False),
    C("asimetria","numeric(5,2)",nn=False,nota="izq/der"),
    C("calidad_promedio","numeric(5,2)",nn=False),
    C("duracion","numeric(7,2)",nn=False),
    C("esfuerzo_percibido","integer",nn=False),
    C("comentarios","text",nn=False),
 ]),
 ("Retroalimentaciones", "Correccion y refuerzo (RF-8, RF-20, RF-21)", "col4", [
    C("id","bigserial",pk=True),
    C("fk_id_registro","bigint",fk="Registros.id"),
    C("tipo","varchar(15)",nota="correccion|refuerzo"),
    C("codigo_evento","varchar(40)",nota="clave emitida por el motor CV"),
    C("mensaje","text",nota="RF-21: lenguaje corriente"),
    C("nro_repeticion","integer",nn=False),
    C("instante","timestamptz"),
    C("canal","varchar(10)",nota="visual|voz|ambos"),
 ]),
]


EXTRAS = {
 "Usuarios": ["UNIQUE (username)",
              "CHECK (rol IN ('Administrador','Kinesiologo','PersonaMayor'))",
              "CHECK (rol = 'PersonaMayor' OR mfa_habilitado = true)"],
 "Pacientes": ["UNIQUE (fk_id_usuario)"],
 "Limitaciones": ["UNIQUE (nombre)"],
 "Ejercicios": ["CHECK (categoria IN ('movilidad','fortalecimiento','equilibrio','flexibilidad'))"],
 "RutinaEjercicio": ["UNIQUE (fk_id_rutina, orden)", "CHECK (orden > 0)"],
 "CapsulaEjercicio": ["UNIQUE (fk_id_capsula, orden)", "CHECK (orden > 0)",
                      "CHECK (series > 0 AND repeticiones_objetivo > 0 AND descanso_segundos >= 0)"],
 "AsignacionesCapsula": ["CHECK (estado IN ('vigente','finalizada','suspendida'))",
                         "CHECK (fecha_termino IS NULL OR fecha_termino >= fecha_inicio)",
                         "CHECK (frecuencia_semanal BETWEEN 1 AND 7)"],
 "Sesiones": ["CHECK (modo IN ('supervisado','autoguiado'))",
              "CHECK (estado IN ('en_curso','completada','interrumpida'))",
              "CHECK (fecha_hora_fin IS NULL OR fecha_hora_fin >= fecha_hora_inicio)",
              "CHECK (fk_id_asignacion IS NOT NULL OR fk_id_rutina IS NOT NULL)"],
 "Registros": ["UNIQUE (fk_id_sesion, fk_id_ejercicio, serie)",
               "CHECK (serie > 0 AND repeticiones_realizadas >= 0)",
               "CHECK (repeticiones_validas IS NULL OR repeticiones_validas <= repeticiones_realizadas)"],
 "Retroalimentaciones": ["CHECK (tipo IN ('correccion','refuerzo'))",
                         "CHECK (canal IN ('visual','voz','ambos'))"],
 "Observaciones": ["CHECK (tipo IN ('observacion','ajuste_plan'))"],
 "Reportes": ["CHECK (formato IN ('PDF','CSV'))", "CHECK (rango_hasta >= rango_desde)"],
 "Bitacora": ["CHECK (accion IN ('crear','editar','eliminar','acceso'))"],
}

INDICES = [
 'CREATE INDEX idx_paciente_kine       ON "Pacientes" (fk_id_kinesiologo);',
 'CREATE INDEX idx_asig_paciente_est   ON "AsignacionesCapsula" (fk_id_paciente, estado);',
 'CREATE INDEX idx_sesion_paciente_fec ON "Sesiones" (fk_id_paciente, fecha_hora_inicio DESC);',
 'CREATE INDEX idx_registro_sesion     ON "Registros" (fk_id_sesion);',
 'CREATE INDEX idx_retro_registro_tipo ON "Retroalimentaciones" (fk_id_registro, tipo);',
 'CREATE INDEX idx_obs_paciente_fecha  ON "Observaciones" (fk_id_paciente, fecha DESC);',
 'CREATE INDEX idx_bitacora_fecha      ON "Bitacora" (fecha_hora DESC);',
]

COLX = {"col0":40, "col1":420, "col2":800, "col3":1180, "col4":1560}

# ---------------- draw.io ----------------
W, HDR, RH = 340, 30, 26
NAMEW = W - 34
def esc(s): return html.escape(str(s), quote=True)

cells, edges = [], []
rowid = {}
ycur = {k: 40 for k in COLX}
for tname, coment, col, cols in TABLAS:
    x, y = COLX[col], ycur[col]
    h = HDR + RH*len(cols)
    ycur[col] = y + h + 60
    tid = "t_" + tname
    cells.append(f'<mxCell id="{tid}" value="{esc(tname)}" style="shape=table;startSize=30;container=1;collapsible=1;childLayout=tableLayout;fixedRows=1;rowLines=0;fontStyle=1;align=center;resizeLast=1;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;" vertex="1" parent="1"><mxGeometry x="{x}" y="{y}" width="{W}" height="{h}" as="geometry"/></mxCell>')
    for i, c in enumerate(cols):
        rid = f"{tid}_r{i}"
        rowid[(tname, c["n"])] = rid
        mark = "PK" if c["pk"] else ("FK" if c["fk"] else "")
        if c["pk"] and c["fk"]: mark = "PF"
        label = f'{c["n"]} : {c["t"]}'
        if not c["nn"]: label += "  (NULL)"
        if c["nota"]: label += f'  // {c["nota"]}'
        fs = "fontStyle=5;" if c["pk"] else ("fontStyle=2;" if c["fk"] else "")
        cells.append(f'<mxCell id="{rid}" value="" style="shape=tableRow;horizontal=0;startSize=0;swimlaneHead=0;swimlaneBody=0;fillColor=none;collapsible=0;dropTarget=0;points=[[0,0.5],[1,0.5]];portConstraint=eastwest;top=0;left=0;right=0;bottom=0;" vertex="1" parent="{tid}"><mxGeometry y="{HDR+RH*i}" width="{W}" height="{RH}" as="geometry"/></mxCell>')
        cells.append(f'<mxCell id="{rid}_c0" value="{mark}" style="shape=partialRectangle;connectable=0;fillColor=none;top=0;left=0;bottom=0;right=0;fontSize=9;fontStyle=1;overflow=hidden;whiteSpace=wrap;html=1;" vertex="1" parent="{rid}"><mxGeometry width="34" height="{RH}" as="geometry"><mxRectangle width="34" height="{RH}" as="alternateBounds"/></mxGeometry></mxCell>')
        cells.append(f'<mxCell id="{rid}_c1" value="{esc(label)}" style="shape=partialRectangle;connectable=0;fillColor=none;top=0;left=0;bottom=0;right=0;align=left;spacingLeft=6;fontSize=10;{fs}overflow=hidden;whiteSpace=wrap;html=1;" vertex="1" parent="{rid}"><mxGeometry x="34" width="{NAMEW}" height="{RH}" as="geometry"><mxRectangle width="{NAMEW}" height="{RH}" as="alternateBounds"/></mxGeometry></mxCell>')

n = 0
for tname, coment, col, cols in TABLAS:
    for c in cols:
        if not c["fk"]: continue
        pt, pc = c["fk"].split(".")
        src, dst = rowid.get((pt, pc)), rowid[(tname, c["n"])]
        if not src: continue
        n += 1
        card = "1" if c["nn"] else "0..1"
        edges.append(f'<mxCell id="e{n}" value="" style="edgeStyle=entityRelationEdgeStyle;rounded=0;html=1;fontSize=10;startArrow=ERone;startFill=0;endArrow=ERmany;endFill=0;strokeColor=#6c8ebf;" edge="1" parent="1" source="{src}" target="{dst}"><mxGeometry relative="1" as="geometry"/></mxCell>')

drawio = ('<mxfile host="app.diagrams.net" agent="Adult-Trainer" version="24.0.0">\n'
 '  <diagram id="mer-adult-trainer" name="MER Adult-Trainer">\n'
 '    <mxGraphModel dx="1400" dy="900" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" '
 'arrows="1" fold="1" page="1" pageScale="1" pageWidth="1169" pageHeight="826" math="0" shadow="0">\n'
 '      <root>\n        <mxCell id="0"/>\n        <mxCell id="1" parent="0"/>\n        '
 + "\n        ".join(cells + edges) +
 '\n      </root>\n    </mxGraphModel>\n  </diagram>\n</mxfile>\n')
open(os.path.join(OUT, "MER_AdultTrainer.drawio"), "w").write(drawio)

# ---------------- DBML ----------------
d = ["// MER Adult-Trainer - Proyecto 4 ICCI / Universidad de Tarapaca",
     "// Pegar en https://dbdiagram.io (gratis) o abrir con la extension DBML de VS Code.",
     "Project adult_trainer {",
     '  database_type: "PostgreSQL"',
     "  Note: 'Modelo objetivo de Adult-Trainer: capsulas de entrenamiento, ejecucion autoguiada, registro de sesiones y plan de mejora.'",
     "}", ""]
refs = []
for tname, coment, col, cols in TABLAS:
    d.append(f"Table {tname} {{")
    for c in cols:
        s = [c["t"]]
        at = []
        if c["pk"]: at.append("pk")
        if not c["nn"]: at.append("null")
        else: at.append("not null")
        nota = c["nota"]
        if nota: at.append(f"note: '{nota}'")
        d.append(f'  {c["n"]} {c["t"]} [{", ".join(at)}]')
        if c["fk"]:
            pt, pc = c["fk"].split(".")
            refs.append(f'Ref: {tname}.{c["n"]} > {pt}.{pc}')
    d.append(f"  Note: '{coment}'")
    d.append("}\n")
d.append("// ---- Relaciones ----")
d += refs
open(os.path.join(OUT, "MER_AdultTrainer.dbml"), "w").write("\n".join(d) + "\n")

# ---------------- SQL (PostgreSQL) ----------------
s = ["-- MER Adult-Trainer - Proyecto 4 (PostgreSQL / Supabase)",
     "-- Importable en Lucidchart (Import Data > ERD from SQL), dbdiagram.io y DBeaver.", ""]
order = [t[0] for t in TABLAS]
# ordenar por dependencias simples
done, out = set(), []
pend = list(TABLAS)
guard = 0
while pend and guard < 100:
    guard += 1
    for t in list(pend):
        deps = {c["fk"].split(".")[0] for c in t[3] if c["fk"]} - {t[0]}
        if deps <= done:
            out.append(t); done.add(t[0]); pend.remove(t)
out += pend
for tname, coment, col, cols in out:
    s.append(f"-- {tname}: {coment}")
    s.append(f'CREATE TABLE "{tname}" (')
    lines, pks = [], [c["n"] for c in cols if c["pk"]]
    for c in cols:
        t = c["t"]
        line = f'    {c["n"]:<26} {t}'
        if c["nn"] and not c["pk"]: line += " NOT NULL"
        if c["fk"]:
            pt, pc = c["fk"].split(".")
            line += f' REFERENCES "{pt}"({pc})'
        lines.append(line)
    if len(pks) == 1 and "serial" in [c["t"] for c in cols if c["pk"]][0]:
        lines = [l.replace("bigserial", "BIGSERIAL PRIMARY KEY", 1) if l.strip().startswith(pks[0]+" ") else l for l in lines]
    elif pks:
        lines.append(f'    PRIMARY KEY ({", ".join(pks)})')
    for e in EXTRAS.get(tname, []):
        lines.append("    " + e)
    s.append(",\n".join(lines))
    s.append(");\n")
s.append("-- Indices de apoyo a las consultas de historial y evolucion (RF-11)")
s += INDICES
open(os.path.join(OUT, "MER_AdultTrainer.sql"), "w").write("\n".join(s) + "\n")

# ---------------- Mermaid ----------------
m = ["erDiagram"]
for tname, coment, col, cols in TABLAS:
    m.append(f"    {tname} {{")
    for c in cols:
        t = c["t"].replace("(", "_").replace(")", "").replace(",", "_").replace(" ", "_")
        k = "PK" if c["pk"] and not c["fk"] else ("PK,FK" if c["pk"] else ("FK" if c["fk"] else ""))
        nota = f' "{c["nota"]}"' if c["nota"] else ""
        m.append(f'        {t} {c["n"]}{" " + k if k else ""}{nota}')
    m.append("    }")
for tname, coment, col, cols in TABLAS:
    for c in cols:
        if not c["fk"]: continue
        pt, pc = c["fk"].split(".")
        card = "||--o{" if c["nn"] else "|o--o{"
        m.append(f'    {pt} {card} {tname} : "{c["n"]}"')
open(os.path.join(OUT, "MER_AdultTrainer.mmd"), "w").write("\n".join(m) + "\n")

print("tablas:", len(TABLAS), "| columnas:", sum(len(t[3]) for t in TABLAS), "| FKs:", n)
