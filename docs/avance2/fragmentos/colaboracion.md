### 5.3.1 SS-01 · Cuentas y acceso

![Figura 15. Colaboración del subsistema SS-01: Cuentas y acceso.](diagramas/colab-ss-01.png)

Los dos modos de entrar (clave del personal clínico y código de la persona mayor) consultan la base con la identidad del servidor, porque cuando alguien ingresa todavía no hay una identidad con la que consultar. La gestión de cuentas (CU-13) sigue el patrón de formulario, ruta y repositorio del resto del sistema. El canal en tiempo real no participa. Interacciones que lo componen: SEC-01a, SEC-01b, SEC-13.

#### Vínculos de SS-01 · Cuentas y acceso

| Vínculo | Casos de uso y mensajes (entre paréntesis, los de rutas alternativas) | Ruta |
|---|---|---|
| Kinesiólogo → Navegador | 01a: 1 | principal |
| Navegador → Rutas Flask | 01a: 2 · 01b: 2 9 · 13: 2 (9) | principal |
| Rutas Flask → Navegador | 01a: 11 (3 4 6 7 8 12) · 01b: 7 11 (3 5 6) · 13: 8 (3 5 7 10 12) | principal |
| Rutas Flask → Repositorio + BD | 01a: 5 10 (9) · 01b: 4 10 · 13: 4 6 (11) | principal |
| Persona mayor → Navegador | 01b: 1 8 | principal |
| Administrador → Navegador | 13: 1 | principal |


### 5.3.2 SS-02 · Gestión clínica

![Figura 16. Colaboración del subsistema SS-02: Gestión clínica.](diagramas/colab-ss-02.png)

La gestión clínica es una cadena de formulario, ruta, reglas puras y repositorio. Las reglas de fechas y solapamiento viven en los servicios y la base las vuelve a garantizar con una restricción de exclusión; lo que toca varias tablas a la vez (guardar o duplicar una cápsula) es una función SQL que corre en una sola transacción. Interacciones que lo componen: SEC-03, SEC-04, SEC-05, SEC-06.

#### Vínculos de SS-02 · Gestión clínica

| Vínculo | Casos de uso y mensajes (entre paréntesis, los de rutas alternativas) | Ruta |
|---|---|---|
| Kinesiólogo → Navegador | 03: 1 5 (11) · 05: 3 7 · 06: 1 | principal |
| Navegador → Rutas Flask | 03: 2 6 (12) · 04: 5 (2 10) · 05: 4 8 (1) · 06: 2 | principal |
| Rutas Flask → Repositorio + BD | 03: 3 8 (13) · 04: 7 (3 11 13) · 05: 5 10 (2) · 06: 3 6 8 | principal |
| Rutas Flask → Navegador | 03: 4 10 (7 9 14) · 04: 9 (6 8 12 14) · 05: 6 12 (9 11) · 06: 9 (5 7 10) | principal |
| Administrador → Navegador | 04: 4 (1) | principal |
| Rutas Flask → Servicios | 06: 4 | principal |


### 5.3.3 SS-03 · Evaluación por visión

![Figura 17. Colaboración del subsistema SS-03: Evaluación por visión.](diagramas/colab-ss-03.png)

La evaluación por visión no pasa por las rutas Flask: el navegador habla directo con el canal Socket.IO y este con el motor, que corre en el mismo proceso. Mientras dura la evaluación el servidor no escribe nada en la base; el resultado se guarda al cerrar (CU-09). Interacciones que lo componen: SEC-08.

#### Vínculos de SS-03 · Evaluación por visión

| Vínculo | Casos de uso y mensajes (entre paréntesis, los de rutas alternativas) | Ruta |
|---|---|---|
| Persona mayor → Navegador | 08: 1 | principal |
| Navegador → Persona mayor | 08: 16 (2) | principal |
| Navegador → Canal Socket.IO | 08: 3 7 17 | principal |
| Canal Socket.IO → Navegador | 08: 6 15 (4 8 10) | principal |
| Canal Socket.IO → Motor de visión | 08: 5 9 | principal |
| Motor de visión → Canal Socket.IO | 08: 11 (12 13 14) | principal |


### 5.3.4 SS-04 · Acompañamiento en sesión

![Figura 18. Colaboración del subsistema SS-04: Acompañamiento en sesión.](diagramas/colab-ss-04.png)

El recorrido de la cápsula corre en el navegador, pero el servidor decide qué ejercicio se mide con un token firmado que sale de los servicios. Lo que se mide con cámara entra por CU-08 y CU-09; lo que no (tiempo o declarado) vuelve por `/mi/sesion/paso`. Interacciones que lo componen: SEC-07.

#### Vínculos de SS-04 · Acompañamiento en sesión

| Vínculo | Casos de uso y mensajes (entre paréntesis, los de rutas alternativas) | Ruta |
|---|---|---|
| Persona mayor → Navegador | 07: 1 7 (15) | principal |
| Navegador → Rutas Flask | 07: 2 8 10 16 (13) | principal |
| Rutas Flask → Repositorio + BD | 07: 3 17 (14) | principal |
| Rutas Flask → Servicios | 07: 4 11 | principal |
| Rutas Flask → Navegador | 07: 6 9 12 18 (5) | principal |


### 5.3.5 SS-05 · Seguimiento y reportes

![Figura 19. Colaboración del subsistema SS-05: Seguimiento y reportes.](diagramas/colab-ss-05.png)

El seguimiento tiene dos entradas: el canal en tiempo real, que guarda lo realizado (CU-09), y las rutas del kinesiólogo, que lo leen (CU-10 y CU-11) o lo anotan (CU-12). Los servicios calculan evolución, adherencia, logro y reporte; la base conserva todo. Interacciones que lo componen: SEC-09, SEC-10, SEC-11, SEC-12.

#### Vínculos de SS-05 · Seguimiento y reportes

| Vínculo | Casos de uso y mensajes (entre paréntesis, los de rutas alternativas) | Ruta |
|---|---|---|
| Navegador → Canal Socket.IO | 09: 1 (2) | principal |
| Canal Socket.IO → Servicios | 09: 3 9 | principal |
| Canal Socket.IO → Navegador | 09: 10 (4 6 7) | principal |
| Canal Socket.IO → Repositorio + BD | 09: 5 8 | principal |
| Kinesiólogo → Navegador | 10: 1 · 11: 1 · 12: 1 | principal |
| Navegador → Rutas Flask | 10: 2 · 11: 2 · 12: 2 (7) | principal |
| Rutas Flask → Navegador | 10: 6 (3 7) · 11: 9 (3 4 7) · 12: 6 (3 5 9 11) | principal |
| Rutas Flask → Repositorio + BD | 10: 4 · 11: 5 8 · 12: 4 (8 10) | principal |
| Rutas Flask → Servicios | 10: 5 · 11: 6 | principal |
