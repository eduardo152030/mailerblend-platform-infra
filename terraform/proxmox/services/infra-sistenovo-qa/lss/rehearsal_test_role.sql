-- Disposable rehearsal only. Never execute on integrated QA or production.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lss_test') THEN
        CREATE ROLE lss_test LOGIN PASSWORD 'lss_test';
    END IF;
END
$$;
ALTER ROLE lss_test NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT LOGIN PASSWORD 'lss_test';
ALTER DATABASE postgres SET lss.cluster_identity = 'lss-migration-rehearsal';
GRANT CONNECT, CREATE ON DATABASE postgres TO lss_test;
ALTER SCHEMA public OWNER TO lss_test;
GRANT ALL ON SCHEMA public TO lss_test;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO lss_test;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO lss_test;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
GRANT ALL PRIVILEGES ON TABLES TO lss_test;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
GRANT ALL PRIVILEGES ON SEQUENCES TO lss_test;
