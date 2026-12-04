CREATE TABLE linkedin_leads (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    contacto_id uuid,
    linkedin_url varchar(500) NOT NULL UNIQUE,
    full_name varchar(255) NOT NULL,
    title varchar(255), company varchar(255), location varchar(255),
    pack_candidate varchar(50), segment varchar(100), status varchar(50) NOT NULL DEFAULT 'NEW',
    lead_score integer, score_breakdown jsonb,
    invite_sent_at timestamptz, accepted_at timestamptz,
    wait_window_days integer DEFAULT 14, next_action_at timestamptz,
    web_signal_hash varchar(64), web_last_checked_at timestamptz,
    places_place_id varchar(255), places_rating numeric(2,1), places_user_ratings_total integer,
    places_types text[], places_website varchar(500), places_address text,
    places_last_checked_at timestamptz, places_signal_hash varchar(64),
    signal_changed boolean DEFAULT false, last_signal_check_at timestamptz,
    ab_test_group varchar(50), research_data jsonb, research_depth varchar(20),
    research_completed_at timestamptz,
    last_attempt_at timestamptz, total_attempts integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT NOW(), updated_at timestamptz NOT NULL DEFAULT NOW()
);
CREATE TABLE linkedin_attempts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    linkedin_lead_id uuid NOT NULL REFERENCES linkedin_leads(id) ON DELETE CASCADE,
    attempt_type varchar(50) NOT NULL, result varchar(50) NOT NULL,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    attempted_at timestamptz NOT NULL DEFAULT NOW()
);
CREATE TABLE linkedin_approvals (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    linkedin_lead_id uuid NOT NULL REFERENCES linkedin_leads(id) ON DELETE CASCADE,
    draft_message text NOT NULL, ai_rationale text,
    approved boolean, final_message text, angle varchar(50), pain_assessment varchar(50),
    human_note text, approved_at timestamptz, approved_by varchar(255),
    created_at timestamptz NOT NULL DEFAULT NOW()
);
CREATE TABLE linkedin_conversations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    linkedin_lead_id uuid NOT NULL REFERENCES linkedin_leads(id) ON DELETE CASCADE,
    message_text text NOT NULL, direction varchar(20), sent_by varchar(255),
    sentiment varchar(50), intent varchar(50), sent_at timestamptz DEFAULT NOW()
);
