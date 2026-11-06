-- HU-29: la base no admite contraseñas en texto plano.
--
-- La columna password solo puede guardar un valor derivado con scrypt (o pbkdf2, el método anterior de werkzeug que la
-- aplicación sustituye al primer ingreso). La restricción se crea NOT VALID: se aplica a toda fila nueva o modificada, pero
-- no revisa las existentes, porque las cuentas heredadas del prototipo (texto plano) deben migrarse antes con
--     flask --app app migrar-contrasenas
-- y recién entonces puede validarse con
--     alter table "Usuarios" validate constraint usuarios_password_derivada;
-- Idempotente.

do $$
begin
    if not exists (select 1 from pg_constraint where conname = 'usuarios_password_derivada') then
        alter table "Usuarios"
            add constraint usuarios_password_derivada check (password ~ '^(scrypt|pbkdf2):') not valid;
    end if;
end $$;

comment on constraint usuarios_password_derivada on "Usuarios" is
    'HU-29: nunca texto plano; solo valores derivados (scrypt:N:r:p$sal$hash o pbkdf2:...).';
