"""Comandos de mantenimiento: ``flask --app app migrar-contrasenas`` y ``flask --app app purgar-grabaciones`` (ver docs/seguridad_controles.md)."""

from datetime import datetime, timezone

import click

from app.repositories import get_repo
from app.services import grabaciones, migracion_contrasenas
from app.services.almacen_video import get_almacen

_POR_RONDA = 200
_RONDAS_DE_PURGA = 100      # x 200 por ronda = 20.000 videos por pasada: de sobra para un cron diario
_TOPE_DE_LA_BASE = 1000     # PostgREST nunca devuelve mas filas que esto en una respuesta (max_rows de supabase/config.toml)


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

    @app.cli.command("purgar-grabaciones")
    @click.option("--simular", is_flag=True, help="Solo cuenta los videos vencidos, sin borrar nada.")
    def purgar_grabaciones(simular):
        """Borra los videos de los ejercicios que ya vencieron (por defecto a los 14 dias): el archivo y su fila. Pensado para un cron diario."""
        repo, almacen, ahora = get_repo().como_servicio(), get_almacen(), datetime.now(timezone.utc)
        if simular:
            vencidas, _ = grabaciones.purgar(repo, almacen, ahora, limite=_TOPE_DE_LA_BASE, simular=True)
            click.echo(f"Vencidas: {vencidas}" + (" o mas" if vencidas >= _TOPE_DE_LA_BASE else ""))
            return
        borradas = fallidas = 0
        for _ in range(_RONDAS_DE_PURGA):
            hechas, falladas = grabaciones.purgar(repo, almacen, ahora, _POR_RONDA)
            borradas, fallidas = borradas + hechas, fallidas + falladas
            if not hechas or hechas + falladas < _POR_RONDA:    # no queda mas, o lo que queda falla: otra vuelta daria lo mismo
                break
        click.echo(f"Borradas: {borradas}")
        click.echo(f"Fallidas: {fallidas}")
        if fallidas:
            click.echo("Las fallidas quedan para el proximo pase (la fila se conserva hasta borrar su archivo).")
