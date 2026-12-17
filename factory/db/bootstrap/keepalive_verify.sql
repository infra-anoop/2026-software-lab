-- Run as lab_keepalive (create.sh and rotate.sh do this after every password change).
-- Changes nothing: everything runs inside a rolled-back transaction.

BEGIN;

DO $verify$
BEGIN
    IF current_user <> 'lab_keepalive' THEN
        RAISE EXCEPTION 'verify: connected as %, not lab_keepalive', current_user;
    END IF;
END
$verify$;

SELECT 1;

DO $public$
BEGIN
    BEGIN
        EXECUTE 'CREATE TABLE public.keepalive_verify_probe (id integer)';
    EXCEPTION WHEN insufficient_privilege THEN
        RETURN;
    END;
    RAISE EXCEPTION 'verify: lab_keepalive can create tables in public';
END
$public$;

ROLLBACK;
