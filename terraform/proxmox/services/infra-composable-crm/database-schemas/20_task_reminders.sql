BEGIN;
CREATE TABLE crm_notifications.task_reminder_delivery (
    task_id uuid NOT NULL REFERENCES public.pendientes(id) ON DELETE CASCADE,
    scheduled_at timestamptz NOT NULL,
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 6),
    next_attempt_at timestamptz NOT NULL DEFAULT now(),
    last_error text,
    sent_at timestamptz,
    PRIMARY KEY (task_id, scheduled_at)
);
REVOKE ALL ON crm_notifications.task_reminder_delivery FROM PUBLIC;
COMMIT;
