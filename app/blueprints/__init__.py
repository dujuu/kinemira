"""Blueprints de la aplicacion, uno por area funcional."""

from app.blueprints import (admin, auditoria, auth, capsulas, ejercicios, errores, grabaciones, ingreso, kine, legacy, mi,
                            pacientes, panel, perfil, programa, rutinas, seguimiento, sesiones, usuarios, vision)

BLUEPRINTS = (auth, perfil, errores, admin, auditoria, usuarios, ejercicios, kine, pacientes, panel, sesiones, rutinas,
              capsulas, programa, seguimiento, ingreso, mi, grabaciones, vision, legacy)


def register_blueprints(app):
    for modulo in BLUEPRINTS:
        app.register_blueprint(modulo.bp)
