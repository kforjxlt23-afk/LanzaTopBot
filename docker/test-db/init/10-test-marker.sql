-- Mark the database created by the db-test container as a test database.
-- Integration tests refuse to run unless lanzatop.environment equals 'test'.
DO $$
BEGIN
    EXECUTE format(
        'ALTER DATABASE %I SET lanzatop.environment = %L',
        current_database(),
        'test'
    );
END
$$;
