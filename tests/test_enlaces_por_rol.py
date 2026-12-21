"""Ningun enlace de una pantalla apunta a una ruta que el rol de quien la ve no puede usar.

El servidor solo entrega al navegador las rutas de su rol (app/pagina.py::mapa_de_rutas); ``urlFor`` de una ruta que no esta
devuelve «#»: un enlace que no lleva a ninguna parte (la auditoria del administrador mostraba «Paciente n.º 5» asi).
"""

import inspect
import os
import re

from tests.conftest import RAIZ

PAGINAS = os.path.join(RAIZ, "front", "src", "paginas")
# (pantalla, endpoint) que se usan solo cuando el rol que la ve SI tiene la ruta (la pantalla lo comprueba o depende del contexto).
PROTEGIDOS = {("EvaluacionKine", "pacientes.ficha"), ("EvaluacionKine", "pacientes.listar"), ("EvaluacionKine", "vision.sesion_asignada"),
              ("EvaluacionKine", "grabaciones.subir")}


def test_las_pantallas_no_enlazan_a_rutas_de_otro_rol(app):
    roles = {e: getattr(f, "roles_permitidos", None) for e, f in app.view_functions.items()}
    paginas = {}
    for endpoint, f in app.view_functions.items():
        try:
            fuente = inspect.getsource(inspect.unwrap(f))
        except (OSError, TypeError):
            continue
        for pagina in re.findall(r"""\bpagina\(\s*["'](\w+)["']""", fuente):
            paginas.setdefault(pagina, set()).add(endpoint)
    huecos = []
    for pagina, endpoints in sorted(paginas.items()):
        ruta = os.path.join(PAGINAS, pagina + ".vue")
        if not os.path.exists(ruta):
            continue
        quienes = set()
        for e in endpoints:
            quienes |= set(roles[e] or ())
        with open(ruta, encoding="utf-8") as f:
            codigo = f.read()
        usados = set(re.findall(r"""urlFor\(\s*['"]([\w.]+)['"]""", codigo))
        comprobados = set(re.findall(r"""hayRuta\(\s*['"]([\w.]+)['"]""", codigo))   # la pantalla solo lo enlaza si el rol lo tiene
        for destino in sorted(usados):
            permitidos = roles.get(destino)
            if permitidos is None or destino in comprobados or (pagina, destino) in PROTEGIDOS:
                continue
            if quienes - set(permitidos):
                huecos.append((pagina, destino, sorted(quienes - set(permitidos))))
    assert not huecos, huecos
