-- Primer arranque de la base: contraseñas de los roles con los que se conectan PostgREST y Storage.
-- (Si se cambia POSTGRES_PASSWORD después, ver DEPLOYMENT.md: este archivo solo corre con el volumen vacío.)
\set clave `echo "$POSTGRES_PASSWORD"`
alter user authenticator with password :'clave';
alter user supabase_storage_admin with password :'clave';
