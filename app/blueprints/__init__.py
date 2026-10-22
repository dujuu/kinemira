"""Blueprints de la aplicacion, uno por area funcional."""

from app.blueprints import (admin, auditoria, auth, capsulas, ejercicios, errores, kine, legacy, pacientes, perfil,
                            programa, rutinas, sesiones, usuarios, vision)

BLUEPRINTS = (auth, perfil, errores, admin, auditoria, usuarios, ejercicios, kine, pacientes, sesiones, rutinas,
              capsulas, programa, vision, legacy)


def register_blueprints(app):
    for modulo in BLUEPRINTS:
        app.register_blueprint(modulo.bp)
