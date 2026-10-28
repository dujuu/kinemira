# Bibliotecas de terceros (servidas desde el propio servidor)

No hay CDN ni kits externos: la app funciona sin internet y la política de
seguridad (CSP) no necesita permitir ningún origen ajeno.

| Biblioteca | Versión | Origen | Licencia |
|---|---|---|---|
| Bootstrap (css + bundle js) | 5.3.2 | paquete npm `bootstrap@5.3.2`, `dist/` | MIT |
| htmx (htmx.min.js) | 2.0.10 | paquete npm `htmx.org@2.0.10`, `dist/` (archivo idéntico al del paquete; integridad del paquete verificada contra npm) | Zero-Clause BSD |
| Font Awesome Free (css + webfonts woff2) | 6.7.2 | paquete npm `@fortawesome/fontawesome-free@6.7.2` | Iconos CC BY 4.0, fuentes SIL OFL 1.1, código MIT |
| Atkinson Hyperlegible (woff2 latin 400 y 700, en `app/static/fonts/atkinson/`) | 5.3.0 | paquete npm `@fontsource/atkinson-hyperlegible@5.3.0`, `files/` | SIL OFL 1.1 (licencia en `LICENSE.txt` junto a los archivos) |

Los archivos de Bootstrap se verificaron contra los hashes SRI sha384 que
declaraba `base.html` cuando se cargaban desde jsDelivr (coinciden).
Para actualizar: `npm pack <paquete>@<versión>`, copiar los mismos archivos y
actualizar esta tabla; pasar `pip-audit` no cubre estas bibliotecas, revisar sus avisos de seguridad.
