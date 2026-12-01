BEGIN;

CREATE TABLE crm_notifications.form_delivery (
    formulario_id uuid NOT NULL REFERENCES public.formulario_web(id) ON DELETE CASCADE,
    event_type text NOT NULL CHECK (event_type = 'form.submitted'),
    recipient text NOT NULL,
    state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'processing', 'sent', 'failed')),
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 6),
    created_at timestamptz NOT NULL DEFAULT now(),
    next_attempt_at timestamptz NOT NULL DEFAULT now(),
    lease_until timestamptz,
    sent_at timestamptz,
    last_error text,
    PRIMARY KEY (formulario_id, event_type, recipient),
    CHECK ((state = 'processing') = (lease_until IS NOT NULL)),
    CHECK ((state = 'sent') = (sent_at IS NOT NULL))
);

CREATE INDEX form_delivery_pending ON crm_notifications.form_delivery (next_attempt_at, created_at)
    WHERE state = 'pending';
CREATE INDEX form_delivery_processing ON crm_notifications.form_delivery (lease_until)
    WHERE state = 'processing';

COMMIT;
