"""Ayudas comunes de las pruebas de navegador."""


def esperar_animaciones(pagina):
    """Espera a que terminen las animaciones y transiciones FINITAS de la pantalla.

    La capa visual (diseno.css) hace entrar los bloques con un fundido corto. axe mide el color de lo que hay en pantalla en ese
    instante: a medio fundido el texto se mezcla con el fondo y «falla» un contraste que, ya asentado, es correcto. Lo que se prueba
    es el estado final con el movimiento activado (no se apaga). Las animaciones infinitas (halos decorativos) solo se desplazan:
    no tocan el color del texto, así que no se esperan (nunca terminan).
    """
    pagina.evaluate(
        """() => Promise.all(document.getAnimations()
            .filter(a => a.effect && a.effect.getComputedTiming().iterations !== Infinity)
            .map(a => a.finished.catch(() => null)))"""
    )
