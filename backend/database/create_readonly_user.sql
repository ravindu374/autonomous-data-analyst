-- Read-only database user for the app.
-- Run once as the postgres superuser, e.g. in psql:
--     \i backend/database/create_readonly_user.sql
--     \password analyst_readonly
-- CHANGE_ME is only a placeholder: set the real password with \password
-- (never write it into this committed file) and put the same value in
-- backend/.env as DB_PASSWORD. The app itself never connects as postgres.

CREATE ROLE analyst_readonly WITH LOGIN PASSWORD 'CHANGE_ME'
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;

GRANT CONNECT ON DATABASE postgres TO analyst_readonly;
GRANT USAGE ON SCHEMA public TO analyst_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO analyst_readonly;

-- Tables the postgres user creates later are readable too.
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
    GRANT SELECT ON TABLES TO analyst_readonly;

-- Server-side safety nets: every session of this user starts read-only
-- and stops any query that runs longer than 10 seconds.
ALTER ROLE analyst_readonly SET default_transaction_read_only = on;
ALTER ROLE analyst_readonly SET statement_timeout = '10s';
