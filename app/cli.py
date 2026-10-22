"""Comandos de mantenimiento: ``flask --app app migrar-contrasenas`` (ver docs/seguridad_controles.md)."""

import click

from app.repositories import get_repo
from app.services import migracion_contrasenas


def registrar_comandos(app):
    @app.cli.command("migrar-contrasenas")
    @click.option("--simular", is_flag=True, help="Solo cuenta las cuentas pendientes, sin modificar nada.")
    def migrar_contrasenas(simular):
        """Deriva las contrasenas heredadas en texto plano y obliga a cambiarlas en el proximo ingreso (HU-29)."""
        resultado = migracion_contrasenas.migrar(get_repo().como_servicio(), simular=simular)
        verbo = "Pendientes" if simular else "Migradas"
        click.echo(f"{verbo}: {len(resultado['migradas'])}" + (f" ({', '.join(resultado['migradas'])})" if resultado["migradas"] else ""))
        if resultado["sin_clave"]:
            click.echo(f"Sin contrasena (un administrador debe asignarles una): {', '.join(resultado['sin_clave'])}")
        if not simular and (resultado["migradas"] or resultado["sin_clave"]):
            click.echo("Cada cuenta migrada debera cambiar su contrasena al ingresar.")
