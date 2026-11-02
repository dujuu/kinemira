# Pauta de prueba con el kinesiólogo (HU-34)

Misma lógica que la de la persona mayor (`../pauta_prueba_persona_mayor.md`): **quien conduce no ayuda ni explica**. El kinesiólogo trabaja con
**pacientes de ejemplo**, no con personas reales. Califique cada tarea como **sola**, **con_ayuda** o **no_logro**.

| # | Consigna (sin explicar cómo) | Se considera lograda si... | Guía en el manual |
|---|---|---|---|
| K1 | «Entre al sistema.» | llega a su inicio | §1 |
| K2 | «Registre un paciente nuevo.» | el paciente queda en su lista | §3 |
| K3 | «Arme una cápsula con tres ejercicios y guárdela.» | la cápsula aparece en su lista | §4 |
| K4 | «Asígnela al paciente por tres semanas, tres veces por semana.» | aparece como cápsula vigente | §5 |
| K5 | «Deje al paciente listo para que entre solo desde su casa.» | genera el código o el enlace y entiende que se muestra una vez | §5 |
| K6 | «Haga la sesión junto con el paciente en su pantalla.» | abre la sesión supervisada y la conduce | §6 |
| K7 | «Vea cómo viene el paciente y anote algo que observó.» | encuentra la pestaña Evolución y guarda una observación | §7 |
| K8 | «Descargue el reporte para adjuntarlo a la ficha.» | descarga el PDF y entiende a quién pertenece | §8 |

## Preguntas de cierre (anotar la frase textual)
1. ¿Qué fue lo más fácil? ¿Lo más difícil o confuso?
2. ¿Los ejercicios y las dosis de la cápsula le sirven como están, o qué cambiaría?
3. **Las frases que dice la voz** («Más despacio, con calma», «Mantén la espalda más derecha»…): ¿las valida o las cambiaría?
   *(Están pendientes de su validación en `app/static/datos/frases_guia.json`.)*
4. **Adherencia:** ¿cuántos días sin actividad considera que son abandono? *(Hoy el sistema avisa desde 7; lo define usted.)*
5. **Ejercicios no aptos:** ¿qué ejercicios no corresponden para cada limitación? *(La matriz la entrega el cliente; hoy está vacía.)*
6. ¿El reporte PDF le sirve para la ficha clínica? ¿Qué le falta?
7. ¿Lo usaría con sus pacientes tal como está?

## Qué se hace con las respuestas 3, 4 y 5
Son decisiones **clínicas del cliente**. Se anotan tal cual y se cargan donde corresponde: frases en `frases_guia.json`, umbral en
`ADHERENCIA_DIAS_SIN_ACTIVIDAD` y la matriz en la pantalla de edición de cada ejercicio («No apto para…», solo administrador).
