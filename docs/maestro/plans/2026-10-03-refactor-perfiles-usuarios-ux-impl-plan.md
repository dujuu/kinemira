---
title: "Refactor de perfiles, usuarios y UX/UI Implementation Plan"
design_ref: "docs/maestro/plans/2026-10-03-refactor-perfiles-usuarios-ux-design.md"
created: "2026-10-03T05:00:00Z"
status: "approved"
total_phases: 7
estimated_files: 40
task_complexity: "complex"
---

# Refactor de perfiles, usuarios y UX/UI Implementation Plan

Detalle completo de decisiones, rutas y riesgos: `/home/duju/.claude/plans/shiny-nibbling-parnas.md`.
Prefijo `P/` = `GerontoApp-Modular/GerontoApp-Modular/`. Plantillas en `P/app/templates/`, estáticos en `P/app/static/`.
Ejecución: **secuencial** (`MAESTRO_EXECUTION_MODE=sequential`). Sin commits.

## Dependency Graph

```
1 ux-designer ─> 2 design-system-engineer ─┐
                                            ├─> 4 coder (login/perfil/usuarios) ─> 5 coder (ficha paciente + vistas) ─┬─> 6 tester
3 coder (auth/migración/repos) ────────────┘                                                                          └─> 7 a11y audit
```

## Execution Strategy

| Stage | Phases | Execution | Agent Count | Notes |
|-------|--------|-----------|-------------|-------|
| 1 | 1, 3 | Sequential | 1 | Spec UX y backend base son independientes |
| 2 | 2 | Sequential | 1 | Tokens y layout |
| 3 | 4 | Sequential | 1 | Controllers sección auth/usuarios |
| 4 | 5 | Sequential | 1 | Controllers sección pacientes |
| 5 | 6, 7 | Sequential | 1 | Tests y auditoría |
| 6 | review | Sequential | 1 | code-reviewer |

## Phase 1: Spec UX de perfiles y usuarios
### Agent: ux-designer
### Parallel: No
Files to Create: `docs/ux/perfiles-usuarios.md` — flujos (login, perfil, usuarios, ficha de paciente), wireframes en texto, copy en español, estados vacíos/error, criterios de accesibilidad.
Validation: documento cubre las 5 pantallas y el copy de cada botón/mensaje.
Dependencies: Blocked by None.

## Phase 2: Sistema de diseño, layout base y partials
### Agent: design-system-engineer
### Parallel: No
Files to Create: `P/app/static/css/tokens.css`, `components.css`; `P/app/templates/layouts/baseLayout.html`; `partials/_navbar.html`, `_flash.html`, `_empty_state.html`, `_page_header.html`.
Files to Modify: `layouts/kineLayout.html`, `adminLayout.html`, `loginLayout.html` (extienden de baseLayout, sin `<style>` ni `style=`), `static/css/styles.css` (usa tokens; quitar `.btn{border:1px solid black}` global y `overflow:hidden` del `.container`).
Details: `lang="es"`, sin `user-scalable=no`; navbar por rol con menú de usuario (nombre, rol, Mi perfil, Cerrar sesión con texto, logout por POST con CSRF); flash con `role="status"` sin `hideAlert` frágil; paleta `#2e44ad/#2b66f0/#eb6c36` en tokens; logo y nombre de institución en una sola constante/partial. No renombrar endpoints.
Validation: grep sin `style=` ni `<style>` en layouts; plantillas renderizan.
Dependencies: Blocked by 1.

## Phase 3: Endurecimiento de auth, migración y repositorio
### Agent: coder
### Parallel: No
Files to Create: `P/app/auth.py` (hash/check con werkzeug, `roles_required`, `owns_paciente`), `P/app/repositories.py`, `P/supabase/migrations/20261003000000_usuarios_perfil.sql` (`activo`, `creado_en`, `ultimo_acceso`), `P/scripts/hash_seed.py`.
Files to Modify: `P/app/models.py` (`Usuario` sin `password`; `load_user` devuelve `None` si no existe o inactivo).
Details: re-hash on-login para cuentas legadas en texto plano; repositorio inyectable para poder testear con fakes. No tocar `functions.py`/`socket_events.py`.
Validation: `python -c "import app"` o import de módulos sin error; migración SQL válida.
Dependencies: Blocked by None.

## Phase 4: Login, Mi perfil y administración de usuarios
### Agent: coder
### Parallel: No
Files to Modify: `P/app/controllers.py` (solo secciones login/logout/usuarios/perfil), `templates/views/otros/login.html`.
Files to Create: `views/perfil/perfil.html`, `views/admin/usuarios/listarUsuarios.html`, `views/admin/usuarios/formUsuario.html`.
Details: login con mensaje único de error, rol desconocido manejado, `next` validado, logout POST; `/perfil` (nombre, cambio de contraseña con la actual); `/usuarios`, `/usuarios/nuevo`, `/usuarios/<id>/editar`, `/desactivar`, `/reactivar`, `/restablecer` (solo Administrador); reemplazar el stub `listar_usuarios`; aplicar `roles_required` a las rutas de admin existentes. Endpoints existentes estables.
Validation: servidor arranca; rutas responden según rol.
Dependencies: Blocked by 2, 3.

## Phase 5: Ficha de paciente y vistas con nuevos componentes
### Agent: coder
### Parallel: No
Files to Modify: `P/app/controllers.py` (solo sección pacientes/sesiones/rutinas), vistas `CRUDpacientes/*`, `CRUDsesiones/*`, `kine.html`, `admin.html`, `404.html`, `500.html`.
Files to Create: `CRUDpacientes/fichaPaciente.html` (pestañas Datos/Sesiones/Rutinas), `views/otros/403.html`, ruta `/paciente/<id>`.
Details: `owns_paciente` en listar/info/editar/eliminar paciente, sesiones y rutinas; corregir el redirect de `editar_paciente` (falta `id_kinesiologo`); eliminar por POST con confirmación; estados vacíos; sin estilos inline.
Validation: kinesiólogo accediendo a paciente ajeno → 403; `/video_template` sigue cargando.
Dependencies: Blocked by 4.

## Phase 6: Tests
### Agent: tester
### Parallel: No
Files to Create: `P/tests/conftest.py` (app con repositorio fake), `test_auth.py`, `test_usuarios.py`, `test_pacientes.py`, `test_rutas.py` (recorre `app.url_map` y renderiza), `P/requirements-dev.txt`.
Validation: `pytest tests/` verde.
Dependencies: Blocked by 5.

## Phase 7: Auditoría de accesibilidad
### Agent: accessibility-specialist
### Parallel: No
Solo lectura: auditoría WCAG 2.1 AA de login, perfil, usuarios y ficha; informe de hallazgos en la respuesta.
Dependencies: Blocked by 5.

## File Inventory
Ver listas por fase; ~40 archivos entre CSS, plantillas, módulos Python, migración, tests y docs.

## Risk Classification

| Phase | Risk | Rationale |
|-------|------|-----------|
| 1 | LOW | Solo documentación |
| 2 | MEDIUM | Afecta todos los layouts |
| 3 | HIGH | Autenticación y migración de datos |
| 4 | HIGH | Toca login y rutas de admin |
| 5 | MEDIUM | Muchas vistas, un controller compartido |
| 6 | LOW | Solo tests |
| 7 | LOW | Solo lectura |

## Execution Profile

```
Execution Profile:
- Total phases: 7
- Parallelizable phases: 4 (en 2 batches posibles)
- Sequential-only phases: 3
- Modo elegido: sequential (fijado por MAESTRO_EXECUTION_MODE)
```
