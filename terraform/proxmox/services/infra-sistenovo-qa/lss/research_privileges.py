"""Preserve append-only research tables after legacy broad grant reconciliation."""
RESEARCH_PRIVILEGES = """
DO $$
BEGIN
    IF to_regclass('public.linkedin_research_evidence') IS NOT NULL THEN
        REVOKE UPDATE, DELETE ON public.linkedin_research_evidence FROM lss_crm;
    END IF;
    IF to_regclass('public.linkedin_research_requests') IS NOT NULL THEN
        REVOKE DELETE ON public.linkedin_research_requests FROM lss_crm;
    END IF;
END
$$;
"""
