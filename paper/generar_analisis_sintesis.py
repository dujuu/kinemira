# -*- coding: utf-8 -*-
"""Genera el documento único de síntesis pedido por Juan (2026-09-04):

Un solo PDF que junta, en este orden, lo que antes estaba repartido entre
las versiones A y B de "Análisis del problema":
  1. El dolor (quién sufre qué, según la carta del cliente).
  2. La solución que entregó el equipo anterior (2023) y dónde se quedó corta.
  3. Lo que esta etapa de visión computacional ya resolvió.
  4. Lo que falta y cómo se propone trabajarlo, priorizado.

Reutiliza toda la maquetación (tipografía, paleta, tablas, paneles) de
generar_analisis_problema.py — mismo lenguaje visual que las versiones A/B.
"""
import os
from generar_analisis_problema import (
    ROOT, CW, S_LEAD, S_H2, h1, p, bullets, panel, table, build,
)

OUT = os.path.join(ROOT, "Analisis-Problema_Sintesis.pdf")


def story():
    s = []
    s.append(panel(
        "Base de este documento",
        "Junta en un solo documento lo que antes estaban en dos versiones "
        "separadas: la carta del cliente "
        '(<font name="Mono" size="8.6">PLAN-KINE-ADULTO-MAYOR.pdf</font>, '
        "Rodrigo Romo, kinesiólogo), el diagnóstico del código heredado de "
        "2023 y la evidencia del aporte de visión computacional ya cerrado "
        "en esta etapa."))

    # ------------------------------------------------------------------ 01
    s.append(h1("01", "El dolor"))
    s.append(p("El adulto mayor necesita ejercitarse justamente porque dejar "
               "de moverse es lo que lo deteriora. Pero ejercitarse sin "
               "supervisión kinesiológica es riesgoso a esa edad, y no hay "
               "kinesiólogos suficientes para acompañar a cada paciente en "
               "cada repetición. <b>La indicación clínica existe, la "
               "supervisión no alcanza</b> — y ese vacío es distinto para "
               "cada uno de los tres actores del encargo.", S_LEAD))
    s.extend(table(
        ["Quién", "Qué le duele", "Cómo se manifiesta hoy"],
        [["Adulto mayor",
          "No saber si lo está haciendo bien. Nadie lo corrige mientras "
          "ejercita.",
          "La duda se resuelve por el lado malo: o abandona el programa, o "
          "insiste con una técnica que le va a costar una lesión."],
         ["Kinesiólogo<br/><font name='Body' size='7.6' color='#6E8087'>"
          "Rodrigo Romo, guía del proyecto</font>",
          "No poder estar en todas partes. Su tiempo clínico se consume "
          "supervisando repeticiones, que es lo más mecánico de su trabajo.",
          "Evalúa el avance con lo que el paciente recuerda haber hecho, no "
          "con lo que efectivamente hizo."],
         ["Programa / institución",
          "Financiar una intervención cuyo efecto no puede medir paciente "
          "por paciente.",
          "La adherencia se pierde en silencio y no queda rastro de en qué "
          "momento ni por qué el paciente dejó de ejercitar."]],
        [CW * 0.20, CW * 0.40, CW * 0.40]))
    s.append(panel(
        "El dolor de fondo",
        "Los tres dolores son la misma ausencia vista desde tres lugares: "
        "<b>nadie observa la ejecución</b>. El paciente no recibe "
        "corrección, el profesional no recibe evidencia y la institución no "
        "recibe medición. Entre una sesión de kinesiología y la siguiente, "
        "el sistema de salud queda ciego.", tone="amber"))

    # ------------------------------------------------------------------ 02
    s.append(h1("02", "La solución que entregó el equipo anterior"))
    s.append(p("El problema no es que la aplicación no exista: existe. "
               "<b>Adult-Trainer</b> fue entregada en 2023 por un equipo "
               "previo para SENAMA. El problema es que lo entregado es un "
               "prototipo demostrativo — el módulo de visión funciona "
               "aislado, pero el ciclo clínico completo (prescribir → "
               "ejecutar → evaluar → registrar → ajustar) nunca se cierra. "
               "La inspección del código heredado mostró exactamente dónde "
               "se corta:"))
    s.extend(table(
        ["Hallazgo", "Qué encontramos", "Ref."],
        [["Cuenta, pero no recuerda",
          "La tabla Registros existe en la base de datos y ninguna ruta "
          "escribe en ella. Las repeticiones contadas se pierden al cerrar "
          "el stream de video.",
          "N2 · L4"],
         ["Cuenta lo que nadie le pidió",
          "El ejercicio está fijo en el código (siempre flexiones). La "
          "vista de cámara no recibe qué prescribió el kinesiólogo para "
          "ese paciente.",
          "N3 · N4"],
         ["Contaba mal",
          "El temblor cuadro a cuadro de los puntos de MediaPipe se "
          "propagaba al ángulo: un video de 4 flexiones reales se contaba "
          "como 14.",
          "L1"],
         ["Contaba cantidad, no calidad",
          "Una repetición incompleta, brusca o compensada con un solo lado "
          "sumaba igual que una bien hecha. No existía noción de error de "
          "ejecución.",
          "L2 · L3"],
         ["Faltaba lo comprometido",
          "La ayuda de voz y la adaptación a limitaciones físicas del "
          "paciente estaban prometidas en el informe original de 2023 y no "
          "se implementaron.",
          "N1 · N5"]],
        [CW * 0.26, CW * 0.61, CW * 0.13],
        caption="N = comprometido y no implementado en 2023 · L = limitación del "
                "módulo de visión. Referencias al informe de diagnóstico técnico "
                "(julio 2026)."))
    s.append(panel(
        "El dolor, dicho sin rodeos",
        "El equipo anterior entregó un sistema que impresiona en la "
        "demostración y no deja registro. El kinesiólogo sigue exactamente "
        "igual de ciego que antes de que existiera la aplicación — solo "
        "que ahora hay una pantalla mostrando un número que además era "
        "incorrecto."))

    # ------------------------------------------------------------------ 03
    s.append(h1("03", "Lo que esta etapa ya resolvió"))
    s.append(p("Sobre esa base heredada, el bloque de visión computacional de "
               "esta etapa está cerrado y verificado con datos, no es "
               "hipótesis:"))
    s.extend(table(
        ["Frente", "Qué se hizo", "Evidencia"],
        [["Ruido de la estimación de pose "
          "<font name='Mono' size='7.4'>L1</font>",
          "Filtro temporal OneEuro sobre las trayectorias de los puntos "
          "anatómicos, antes de calcular cualquier ángulo.",
          "Jitter −33 % a −50 %; conteo de flexión corregido de 14 a 4."],
         ["Robustez del conteo "
          "<font name='Mono' size='7.4'>L5 · L6</font>",
          "Máquina de estados de sesión (sin persona → validando postura → "
          "contando → persona perdida) que exige postura inicial válida.",
          "Solo cuenta con postura válida; corregido el bug de vista de "
          "perfil."],
         ["Errores de forma "
          "<font name='Mono' size='7.4'>Aporte A</font>",
          "Reglas geométricas: inclinación del tronco en sentadilla, "
          "alineación corporal en flexión, con umbrales calibrados sobre "
          "repeticiones reales.",
          "0 falsas alarmas sobre repeticiones correctas."],
         ["Calidad y simetría "
          "<font name='Mono' size='7.4'>L2 · L3</font>",
          "Rango de movimiento, velocidad angular y asimetría izquierda-"
          "derecha por repetición, sin tocar la lógica de conteo heredada.",
          "Sentadilla 8/8 en las tres métricas; asimetría de flexión "
          "invalidada por perspectiva y declarada como limitación."],
         ["Posturas terapéuticas nuevas",
          "Sentarse-y-pararse y extensión de rodilla sentado, "
          "fundamentadas en el Programa Otago y el chair-stand test de "
          "30 s.",
          "Verificadas con puntos sintéticos; aún sin video propio de "
          "validación visual."],
         ["Auditoría de la retroalimentación en vivo",
          "Revisión de consistencia de lo que ve el paciente en pantalla.",
          "3 defectos corregidos: flecha de dirección invertida, rama de "
          "código inalcanzable en el semáforo, excepción sin capturar que "
          "cortaba el video."]],
        [CW * 0.22, CW * 0.44, CW * 0.34]))
    s.append(panel(
        "Lo que ya no es el problema",
        "El motor de visión computacional está cerrado y medido. Lo que "
        "sigue impidiendo que esto sea una herramienta clínica y no una "
        "demostración ya no es la visión — es el ciclo: que el ejercicio "
        "venga de la rutina del paciente y que el resultado quede "
        "guardado."))

    # ------------------------------------------------------------------ 04
    s.append(h1("04", "Lo que falta y cómo lo trabajaríamos"))
    s.append(p("Cuatro frentes siguen abiertos. Priorizados por cuánto dolor "
               "real eliminan, no por dificultad técnica."))

    s.append(p("1 · Cerrar el ciclo clínico.", S_H2))
    s.append(p("Persistir cada sesión (repeticiones, calidad, alertas) en la "
               "tabla <font name='Mono' size='8.6'>Registros</font> que ya "
               "existe en la base de datos, y parametrizar la vista de "
               "cámara con el ejercicio que el kinesiólogo prescribió para "
               "ese paciente — hoy está fijo en el código. Es lo único que "
               "convierte el prototipo en herramienta, y es literalmente lo "
               "que la carta llama <i>seguimiento</i>. Sin esto, ningún otro "
               "avance de visión importa: el kinesiólogo sigue sin poder "
               "abrir una ficha y ver la evolución."))

    s.append(p("2 · Validar en vivo.", S_H2))
    s.append(p("Con cámara real y al menos un adulto mayor del programa, "
               "incluyendo repeticiones hechas mal a propósito, para "
               "confirmar que las alertas de calidad y forma se disparan "
               "cuando corresponde — no solo que no molestan cuando todo "
               "está bien. Todo lo cerrado en la sección 03 se verificó "
               "hasta ahora con video grabado o landmarks sintéticos, nunca "
               "con el público objetivo real frente a la cámara."))

    s.append(p("3 · Implementar la ayuda de voz.", S_H2))
    s.append(p("Comprometida en el informe de 2023 y nunca entregada — "
               "el cliente la vio funcionando en la demo original. Para alguien "
               "de setenta años agachándose frente a una cámara, la "
               "corrección tiene que escucharse mientras ejercita, no "
               "leerse en una pantalla que no está mirando."))

    s.append(p("4 · Sanear la base técnica.", S_H2))
    s.append(p("Hoy el sistema no corre fuera de Windows y guarda "
               "contraseñas de profesionales en texto plano. Con datos de "
               "pacientes reales de por medio y un cliente que firma —Hogar "
               "de Cristo, con el kinesiólogo Rodrigo Romo como contraparte—, "
               "esto deja de ser deuda técnica interna y pasa a ser "
               "un impedimento para operar el sistema con responsabilidad."))

    s.append(panel(
        "Dónde está el riesgo del proyecto",
        "Con el semestre por delante —cierre el 14 de diciembre de 2026— y "
        "un cliente real, el riesgo ya no es "
        "técnico: el motor de visión está cerrado, medido y documentado. "
        "El riesgo es repetir la historia de 2023 — <b>entregar otra vez "
        "algo que se ve bien en la demostración y no deja registro</b> del "
        "que el kinesiólogo pueda tomar una decisión clínica."))
    return s


SPEC = {
    "eyebrow": "PROYECTO 4  ·  VISIÓN COMPUTACIONAL  ·  ANÁLISIS DEL PROBLEMA",
    "title": ["El dolor, lo entregado", "y lo que falta"],
    "subtitle": ["Documento único: el dolor del encargo, la solución del equipo",
                 "anterior, lo ya resuelto y la propuesta para lo pendiente."],
    "meta": [("Equipo", ["Juan Meneses", "Andrea Navia"]),
             ("Cliente / guía", ["Rodrigo Romo", "Kinesiólogo"]),
             ("Fuentes", ["Carta + diagnóstico", "+ informe de VC"]),
             ("Documento", ["Síntesis", "A + B en uno"])],
    "running": "ANÁLISIS DEL PROBLEMA · SÍNTESIS · DOLOR, ENTREGADO Y PENDIENTE",
    "footer": "TRAINER FOR SENIOR CITIZENS (3RD AGE)  ·  MENESES · NAVIA",
    "pdftitle": "El dolor, lo entregado y lo que falta — Análisis del problema (síntesis)",
    "pdfsubject": "Síntesis del análisis del problema: dolor, solución de 2023, "
                  "aporte de VC ya cerrado y propuesta para lo pendiente",
    "story": None,
}


if __name__ == "__main__":
    SPEC["story"] = story()
    build(SPEC, OUT)
