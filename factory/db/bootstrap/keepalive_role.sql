-- Supabase keep-alive login: no schema, no grants beyond connecting (logins/keepalive.env).
--
-- Applied by create.sh through the Supabase Management API, in one transaction that also
-- sets the login's password (as a SCRAM verifier). Safe to re-run (create.sh --recover).

DO $bootstrap$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lab_keepalive') THEN
        CREATE ROLE lab_keepalive WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
    ELSE
        -- Non-superusers (Supabase's `postgres`) may not name SUPERUSER / REPLICATION / BYPASSRLS here.
        ALTER ROLE lab_keepalive WITH LOGIN;
    END IF;
END
$bootstrap$;

-- Only if the database does not already let every login connect (PostgreSQL's default).
DO $connect$
BEGIN
    IF NOT has_database_privilege('lab_keepalive', current_database(), 'CONNECT') THEN
        EXECUTE format('GRANT CONNECT ON DATABASE %I TO lab_keepalive', current_database());
    END IF;
END
$connect$;

DO $check$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_roles WHERE rolname = 'lab_keepalive'
            AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls)
    ) THEN
        RAISE EXCEPTION 'lab_keepalive has a role attribute beyond LOGIN';
    END IF;
    IF has_schema_privilege('lab_keepalive', 'public', 'CREATE') THEN
        RAISE EXCEPTION 'lab_keepalive can create objects in public (granted to PUBLIC?)';
    END IF;
END
$check$;
