| # | Migración | Qué incorpora | Tablas nuevas | Políticas RLS |
|---|---|---|---|---|
| 1 | `20260707000000_init_schema` | Esquema inicial recreado con Supabase local (7 tablas del prototipo). | Limitaciones, Usuarios, Pacientes, Ejercicios, Sesiones, Rutinas, Registros | — |
| 2 | `20261003000000_usuarios_perfil` | Perfil de usuario: activo, creado_en, ultimo_acceso, debe_cambiar_password. | — | — |
| 3 | `20261021000000_seguridad_rls` | RLS activo y permisos de anon y authenticated revocados (Sprint 1). | — | — |
| 4 | `20261021120000_auditoria_accesos` | Auditoría de accesos de solo agregar (Sprint 1). | Auditoria | — |
| 5 | `20261022100000_rutina_ejercicios` | HU-01: los ejercicios de una rutina, con orden. | RutinaEjercicios | — |
| 6 | `20261022110000_ejercicio_evaluacion_camara` | HU-03: qué ejercicios evalúa la cámara (tipo_evaluacion). | — | — |
| 7 | `20261022120000_registros_evaluacion` | HU-04: guardar el resultado de la evaluación en Registros. | — | — |
| 8 | `20261023100000_modelo_datos_ht06` | HT-06: autoría, baja lógica, claves foráneas restrictivas e índices. | — | — |
| 9 | `20261023110000_catalogo_limitaciones` | HU-06: catálogo de limitaciones físicas. | — | — |
| 10 | `20261023120000_catalogo_otago` | HU-37 y HU-07: biblioteca de ejercicios con dosis por nivel (Otago). | EjercicioNiveles | — |
| 11 | `20261023130000_busqueda_ejercicios` | HU-07: búsqueda sin tildes (unaccent y trigramas). | — | — |
| 12 | `20261023140000_capsulas_y_asignaciones` | HU-08, HU-09 y HU-10: cápsulas, sus ejercicios y asignaciones sin solapamiento. | Capsulas, CapsulaEjercicios, AsignacionesCapsula | — |
| 13 | `20261024100000_acceso_persona_mayor` | HU-12: rol Paciente y acceso por código. | AccesosPaciente | — |
| 14 | `20261024110000_registros_de_capsula` | HU-13 a HU-15 y HU-17: Registros enlazado a cápsula, ejercicio, asignación, modo y medición. | — | — |
| 15 | `20261025100000_contrasenas_cifradas` | HU-29: restricción de contraseñas derivadas. | — | — |
| 16 | `20261025110000_rls_por_rol` | HU-30: políticas de fila por rol y funciones de identidad. | — | 27 |
| 17 | `20261025120000_guia_por_voz` | HU-22: voz activable por paciente. | — | — |
| 18 | `20261026100000_observaciones_y_ajuste_de_plan` | HU-25: observaciones fechadas y ajustar el plan. | Observaciones | 2 |
| 19 | `20261027100000_incompatibilidades` | HU-11: ejercicios no aptos por limitación. | EjercicioIncompatibilidades | 1 |
| 20 | `20261028100000_actividad_de_pacientes` | HU-24: última actividad por paciente (adherencia). | — | — |