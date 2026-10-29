---
title: "Refactor de perfiles, usuarios y UX/UI"
created: "2026-10-03T04:50:00Z"
status: "approved"
authors: ["TechLead", "User"]
type: "design"
design_depth: "standard"
task_complexity: "complex"
---

# Refactor de perfiles, usuarios y UX/UI Design Document

Fuente canónica del diseño aprobado: `/home/duju/.claude/plans/shiny-nibbling-parnas.md` (aprobado por Juan vía ExitPlanMode el 2026-10-03). Este documento resume lo esencial; ante cualquier diferencia manda el plan.

Código objetivo: `GerontoApp-Modular/GerontoApp-Modular/` (rama `proyecto4-senama`, repo git propio). Todas las rutas de archivos de abajo son relativas a ese directorio.

## Problem Statement

La app Flask + Jinja2 + Bootstrap + Supabase no tiene perfil propio ni gestión de usuarios (`listar_usuarios` es un stub), el login guarda y compara contraseñas en texto plano, no hay autorización por rol ni por propiedad de paciente, `editar_paciente` rompe con BuildError, y la UI tiene layouts duplicados, estilos inline, colores hardcodeados y fallos de accesibilidad. Se busca que cuentas, perfiles y usuarios se vean y funcionen de forma profesional, intuitiva y accesible, sin tocar el motor de visión.

## Requirements

### Functional Requirements

1. **REQ-1**: Login con contraseñas hasheadas, migración suave de cuentas legadas en texto plano, mensaje único de error, `next` validado, logout por POST.
2. **REQ-2**: Autorización: rutas de admin solo para Administrador; acceso a pacientes, sesiones y rutinas solo para su kinesiólogo o admin (403 propio).
3. **REQ-3**: `/perfil` (editar nombre, cambiar contraseña con la actual).
4. **REQ-4**: Administración de usuarios (listar con búsqueda, crear, editar, desactivar/reactivar, restablecer contraseña) reemplazando el stub.
5. **REQ-5**: Ficha de paciente `/paciente/<id>` con pestañas Datos / Sesiones / Rutinas; corregir `editar_paciente`.
6. **REQ-6**: Layout base único, navbar por rol con menú de usuario, flash accesible, estados vacíos y páginas 403/404/500 coherentes.

### Non-Functional Requirements

1. **REQ-7**: Accesibilidad WCAG AA básica (`lang="es"`, sin `user-scalable=no`, foco visible, contraste, targets ≥44px).
2. **REQ-8**: Cero `style=` inline y cero `<style>` embebidos en layouts; colores desde `tokens.css`.
3. **REQ-9**: Endpoints existentes estables; `pytest` con Supabase mockeado.

### Constraints

- No tocar `functions.py`, `socket_events.py`, `camara.js`.
- Sin bundler ni framework JS; Bootstrap 5 por CDN se mantiene.
- Marca SENAMA vs Hogar de Cristo: no se cambia sin confirmación; logo y nombre quedan en un solo partial/constante.
- RLS de Supabase fuera de alcance (deuda documentada).
- Nada se commitea.

## Approach

### Selected Approach

**Refactor incremental con endpoints estables** — menor riesgo de romper `url_for` y la cámara, máximo impacto visible, encaja con el stack sin bundler.

### Alternatives Considered

#### Blueprints + reescritura
- **Rejected Because**: obliga a renombrar endpoints en ~20 plantillas sin beneficio visible.

#### SPA / React
- **Rejected Because**: el stack es server-rendered sin bundler.

### Decision Matrix

| Criterio | Peso | Incremental | Blueprints | SPA |
|---|---|---|---|---|
| Riesgo de romper url_for/cámara | 30% | 5 | 2 | 1 |
| Calidad profesional visible | 25% | 4 | 5 | 5 |
| Costo/tiempo | 25% | 4 | 2 | 1 |
| Encaje con stack | 20% | 5 | 4 | 1 |
| **Total** | | **4.5** | 3.2 | 2.0 |

## Architecture

### Component Diagram

```
controllers.py ──> auth.py (hash, roles_required, owns_paciente)
      │
      ├──> repositories.py ──> Supabase (Usuarios, Pacientes)
      └──> templates/layouts/baseLayout.html
              ├─ partials/_navbar, _flash, _empty_state, _page_header
              └─ static/css/tokens.css + components.css
```

### Data Flow

Request → `login_required` → `roles_required` / `owns_paciente` → repositorio → render con layout base. `load_user` devuelve `None` para usuarios inexistentes o inactivos.

### Key Interfaces

```
auth.hash_password(plain) -> str
auth.check_password(hash, plain) -> bool
auth.roles_required(*roles) -> decorator
auth.owns_paciente -> decorator
repositories.get_usuario(id) / get_usuario_por_username(u) / list_usuarios(q) / create_usuario / update_usuario
repositories.get_paciente(id) / list_pacientes_de(kine_id)
```

## Agent Team

| Phase | Agent(s) | Parallel | Deliverables |
|-------|----------|----------|--------------|
| 1 | ux-designer | No | Spec de flujos, wireframes y copy |
| 2 | design-system-engineer | No | Tokens, componentes, base layout, partials |
| 3 | coder | No | Auth hardening, migración, repositorio |
| 4 | coder | No | Login, perfil, usuarios (admin) |
| 5 | coder | No | Ficha de paciente, vistas migradas, 403/404/500 |
| 6 | tester | No | Tests pytest |
| 7 | accessibility-specialist | No | Auditoría WCAG AA |
| 8 | code-reviewer | No | Revisión final |

## Risk Assessment

| Risk | Severity | Likelihood | Mitigation |
|------|----------|------------|------------|
| Romper url_for o la cámara | HIGH | MEDIUM | Endpoints estables; test del url_map |
| Cuentas legadas en texto plano | HIGH | MEDIUM | Re-hash on-login + script |
| Sin infra de tests | MEDIUM | HIGH | Repositorio inyectable y fakes |
| Marca pendiente | MEDIUM | HIGH | Constante única, sin cambiar |
| RLS deshabilitado | HIGH | HIGH | Fuera de alcance; roles/propiedad en app |

## Success Criteria

1. Admin-only devuelve 403 a kinesiólogos y no hay acceso a pacientes ajenos.
2. Sin contraseñas en texto plano en uso ni en el objeto de sesión; cuentas legadas migran al login.
3. `/perfil`, `/usuarios`, `/paciente/<id>` funcionan; el stub desaparece.
4. Cero estilos inline en layouts; colores desde tokens.
5. `lang="es"`, sin `user-scalable=no`, auditoría AA sin críticos.
6. `pytest` verde y `/video_template` sigue cargando.
