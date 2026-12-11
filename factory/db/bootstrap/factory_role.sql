-- Factory: schema and login in the shared lab Supabase project (Build Plan part 7, decision 4).
--
-- Applied by create.sh through the Supabase Management API, in one transaction that also
-- sets the login's password (as a SCRAM verifier). Safe to re-run (create.sh --recover).
-- Creates no tables. Without that password step the login exists but cannot sign in.

DO $bootstrap$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'factory') THEN
        CREATE ROLE factory WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
    ELSE
        -- Non-superusers (Supabase's `postgres`) may not name SUPERUSER / REPLICATION / BYPASSRLS here.
        ALTER ROLE factory WITH LOGIN;
    END IF;
END
$bootstrap$;

CREATE SCHEMA IF NOT EXISTS factory;
REVOKE ALL ON SCHEMA factory FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA factory TO factory;
ALTER ROLE factory SET search_path = factory;

DO $check$
BEGIN
    IF has_schema_privilege('factory', 'public', 'CREATE') THEN
        RAISE EXCEPTION 'factory can create objects in public (granted to PUBLIC?)';
    END IF;
END
$check$;
