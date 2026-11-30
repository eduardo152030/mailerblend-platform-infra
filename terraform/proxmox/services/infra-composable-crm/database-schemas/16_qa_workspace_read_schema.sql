BEGIN;

DO $$
BEGIN
    IF current_database() <> 'sistenovo_qa' THEN
        RAISE EXCEPTION 'This migration is restricted to sistenovo_qa';
    END IF;
END;
$$;

-- Definitions mirror migration 10; only the dashboard read dependencies apply here.
CREATE TABLE IF NOT EXISTS linkedin_activity_log (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Tipo de actividad
    activity_type VARCHAR(50) NOT NULL,
    -- INVITE, MESSAGE, PROFILE_VIEW, SEARCH, CONNECTION_ACCEPT, POST_ENGAGEMENT

    -- Metadata de la actividad
    metadata JSONB,
    -- Ejemplo: {"lead_id": "uuid", "segment": "Pack1_<50reviews", "pack": "GUARDIAN"}

    -- Detección de riesgo
    risk_level VARCHAR(20) DEFAULT 'LOW',
    -- LOW, MEDIUM, HIGH

    cooldown_triggered BOOLEAN DEFAULT FALSE,
    -- TRUE si esta actividad disparó un cooldown

    -- Timestamps
    executed_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),

    -- Índices para queries rápidas
    CONSTRAINT activity_type_check CHECK (
        activity_type IN ('INVITE', 'MESSAGE', 'PROFILE_VIEW', 'SEARCH',
                         'CONNECTION_ACCEPT', 'POST_ENGAGEMENT', 'LINK_CLICK')
    ),

    CONSTRAINT risk_level_check CHECK (
        risk_level IN ('LOW', 'MEDIUM', 'HIGH')
    )
);

CREATE TABLE IF NOT EXISTS linkedin_rate_limits (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Tipo de límite
    limit_type VARCHAR(50) NOT NULL UNIQUE,
    -- DAILY_INVITES_GLOBAL, DAILY_MESSAGES_GLOBAL,
    -- HOURLY_PROFILE_VIEWS, WEEKLY_DEAD_DAYS, etc.

    -- Valor del límite
    limit_value INTEGER NOT NULL,

    -- Metadata
    description TEXT,

    -- Control
    is_active BOOLEAN DEFAULT TRUE,

    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS linkedin_cooldowns (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Razón del cooldown
    trigger_reason VARCHAR(100) NOT NULL,
    -- WEEKLY_DEAD_DAY, NEGATIVE_RESPONSES_SPIKE, MAX_CONVERSATIONS_REACHED,
    -- DAILY_INVITE_CAP_REACHED, DAILY_MESSAGE_CAP_REACHED, MANUAL, etc.

    -- Duración
    cooldown_start TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    cooldown_end TIMESTAMP WITH TIME ZONE NOT NULL,

    -- Estado
    is_active BOOLEAN DEFAULT TRUE,

    -- Metadata adicional
    metadata JSONB,
    -- Ejemplo: {"negative_count": 3, "created_by": "auto"}

    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO crm_qa;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO crm_qa;

COMMIT;
