-- Run as the factory login (create.sh and rotate.sh do this after every password change).
-- Changes nothing: the probe table is created and dropped inside a rolled-back transaction.

BEGIN;

DO $verify$
BEGIN
    IF current_user <> 'factory' THEN
        RAISE EXCEPTION 'verify: connected as %, not factory', current_user;
    END IF;
    IF current_setting('search_path') <> 'factory' THEN
        RAISE EXCEPTION 'verify: search_path is %, not factory', current_setting('search_path');
    END IF;
END
$verify$;

CREATE TABLE factory.verify_probe (id integer);
DROP TABLE factory.verify_probe;

DO $public$
BEGIN
    BEGIN
        EXECUTE 'CREATE TABLE public.factory_verify_probe (id integer)';
    EXCEPTION WHEN insufficient_privilege THEN
        RETURN;
    END;
    RAISE EXCEPTION 'verify: factory can create tables in public';
END
$public$;

ROLLBACK;
