"""Perfil sensorial de la persona (visión y audición): qué ayudas se encienden en SU pantalla y qué avisos recibe el kinesiólogo. Sin Flask.

Cada sentido tiene tres niveles: ``normal``, ``reducida`` y ``ausente``. Lo fija el kinesiólogo en la ficha. Con ``normal`` en los dos el
resultado es EXACTAMENTE lo de siempre: las ayudas son un añadido, nunca un cambio para quien no las necesita.

Principios:

* **El sistema ayuda y advierte; no bloquea ni decide por el kinesiólogo.** La guía por voz que él apaga se respeta; si la persona no ve y
  la voz está apagada, se le AVISA a él (no se vuelve a encender sola). Apagarla es lo correcto si la persona ya usa un lector de pantalla
  (TalkBack, VoiceOver): con las dos voces a la vez no se entiende ninguna.
* **Ningún aviso viaja por un solo canal.** Lo que se dice también se ve (ya era así) y, para quien no ve, lo que se ve también se dice.
* **Sin destellos.** Las ayudas visuales son fijas (más grandes, más contraste): un parpadeo puede dañar a quien tiene epilepsia
  fotosensible, y una persona mayor puede no saberlo (WCAG 2.3.1).
* **Sordoceguera:** ni la voz ni la pantalla bastan. El camino es la sesión acompañada (la «sesión supervisada» que ya existe); el
  sistema mide y registra, la guía física la da quien acompaña. No se promete autonomía.

PENDIENTE_VALIDAR por el kinesiólogo del cliente: qué ejercicios son seguros sin acompañante para quien no ve (aquí solo se advierte para
equilibrio y caminata) y la velocidad de la voz para quien oye con dificultad. Nada de esto se ha probado con personas reales."""

NIVELES = ("normal", "reducida", "ausente")
OPCIONES_VISION = [("normal", "Ve con normalidad"), ("reducida", "Baja visión"), ("ausente", "No ve")]
OPCIONES_AUDICION = [("normal", "Oye con normalidad"), ("reducida", "Oye con dificultad"), ("ausente", "No oye")]
TEXTO_VISION = dict(OPCIONES_VISION)
TEXTO_AUDICION = dict(OPCIONES_AUDICION)
TIPOS_CON_RIESGO_SIN_VISTA = ("equilibrio", "caminata")      # PENDIENTE_VALIDAR: lista inicial, a confirmar con el kinesiologo
VELOCIDAD_VOZ_AUDICION_REDUCIDA = 0.75                       # PENDIENTE_VALIDAR; la normal es 0.9 (voz.js)


def nivel(valor):
    """El nivel guardado, o ``normal`` si falta o es desconocido (una fila antigua no debe romper la pantalla de la persona)."""
    return valor if valor in NIVELES else "normal"


def ayudas(paciente):
    """Ayudas de la pantalla de la persona. Viaja al navegador: solo valores simples."""
    p = paciente or {}
    vision, audicion = nivel(p.get("vision")), nivel(p.get("audicion"))
    no_ve, ve_poco = vision == "ausente", vision == "reducida"
    no_oye, oye_poco = audicion == "ausente", audicion == "reducida"
    voz = p.get("guia_por_voz", True) is not False and not no_oye           # la voz que el kinesiologo apaga se respeta; sin oido, no sirve
    return {
        "vision": vision, "audicion": audicion, "voz": voz,
        "velocidad_voz": VELOCIDAD_VOZ_AUDICION_REDUCIDA if oye_poco else None,
        "leer_instrucciones": no_ve and voz,          # al presentar el ejercicio, lo dice entero
        "guia_encuadre": no_ve and voz,               # le dice hacia donde moverse para quedar frente a la camara
        "manejo_sin_pantalla": no_ve and voz,         # Enter, espacio o un toque en la pantalla empiezan; Escape detiene
        "avisos_visuales": no_oye or oye_poco,        # correcciones, numero y estado de camara mas grandes y fijos
        "texto_grande": ve_poco,
        "acompanante": no_ve and no_oye,
    }


def advertencias(paciente, tipos_del_plan=()):
    """Avisos para el kinesiologo sobre la persona y su plan (una lista de textos; vacia si no hay nada). Informan; no bloquean."""
    p = paciente or {}
    vision, audicion = nivel(p.get("vision")), nivel(p.get("audicion"))
    voz_encendida = p.get("guia_por_voz", True) is not False
    salida = []
    if vision == "ausente" and audicion == "ausente":
        salida.append("No ve ni oye: ni la voz ni la pantalla le sirven. Conviene hacer sus sesiones con acompañante, usando la «Sesión supervisada»; "
                      "el sistema mide y registra, pero la guía física la da quien acompaña.")
        return salida
    if vision == "ausente":
        if not voz_encendida:
            salida.append("No ve y la guía por voz está desactivada: si no usa un lector de pantalla, no recibe ninguna indicación. Si lo usa, es lo correcto: "
                          "así no se oyen dos voces a la vez. Si no, actívala en la pestaña Programa.")
        riesgosos = sorted({t for t in tipos_del_plan if t in TIPOS_CON_RIESGO_SIN_VISTA})
        if riesgosos:
            salida.append("No ve y su plan incluye ejercicios de " + " y ".join(riesgosos) + ": conviene que los haga con apoyo firme o "
                          "con acompañante (usa la «Sesión supervisada»). El sistema no lo impide.")
    if audicion == "ausente" and voz_encendida:
        salida.append("No oye: la guía por voz no se usa en su pantalla (todo lo que dice se muestra escrito y más grande).")
    return salida
