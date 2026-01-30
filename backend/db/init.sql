-- =============================================================================
-- Artha.ai - Database Initialization Script
-- This script runs when PostgreSQL container is first created
-- =============================================================================

-- Create extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";  -- For text search

-- Log successful initialization
DO $$
BEGIN
    RAISE NOTICE 'Artha.ai database initialized successfully!';
END $$;
