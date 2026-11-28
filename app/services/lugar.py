"""Dónde hizo la persona sus ejercicios: en casa o de forma presencial. Sin Flask ni base de datos.

Sirve para ver si una persona solo entrena cuando viene al centro («cuando llega») o también por su cuenta. Se DEDUCE de lo que
``Registros.modo`` ya guarda, sin una columna nueva ni datos supuestos almacenados:

* ``autoguiado``  (la persona hace su cápsula sola, desde su pantalla)  →  **en casa**
* ``supervisado`` (el kinesiólogo la acompaña en la sesión supervisada)  →  **presencial**
* ``rutina`` (el kinesiólogo evalúa un ejercicio con la cámara) y lo anterior a las cápsulas, que no traía ``modo`` y siempre lo
  hacía el kinesiólogo desde su pantalla  →  **presencial**
* ``presencial`` (el kinesiólogo mide a un paciente en la pantalla de tiempo real, sin rutina ni cápsula)  →  **presencial**

SUPUESTO QUE HAY QUE DECIR: «en casa» es «sola, desde su propia pantalla». Una persona que usa una pantalla del centro SIN el
kinesiólogo también cuenta como «en casa». Si eso pasa en la práctica, el siguiente paso es que el kinesiólogo marque el acceso como
«en el centro» (no está hecho). Hasta entonces la palabra honesta para el dato es «sola» más que «en su casa»; se usa «en casa» porque
es lo que se le pidió ver y lo más probable."""

CASA = "casa"
PRESENCIAL = "presencial"
TEXTO = {CASA: "En casa", PRESENCIAL: "Presencial"}


def de_registro(registro):
    """``"casa"`` si la serie la hizo la persona sola; ``"presencial"`` en cualquier otro caso (incluido un registro sin ``modo``)."""
    return CASA if (registro or {}).get("modo") == "autoguiado" else PRESENCIAL
