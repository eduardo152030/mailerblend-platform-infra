/** Fields returned by the LinkedIn sourcing read endpoints and used by CRM UI. */
export interface SourcingLead {
  id: string;
  full_name: string;
  title?: string | null;
  company?: string | null;
  location?: string | null;
  segment?: string | null;
  pack_candidate?: string | null;
  status?: string;
  lead_score?: number | null;
  linkedin_url?: string | null;
  total_attempts?: number;
  score_breakdown?: string | Record<string, unknown> | null;
  created_at?: string;
  updated_at?: string;
  last_attempt_at?: string | null;
}

export interface SourcingConversation {
  id: string;
  direction: string;
  sent_at: string;
  sent_by: string;
  message_text: string;
  sentiment: string | null;
  intent: string | null;
}

export interface SourcingAttempt {
  attempted_at: string;
  attempt_type: string;
  result: string;
  metadata: string | Record<string, unknown> | null;
}

export interface SourcingApproval {
  action_type?: string;
  id: string;
  approved: boolean | null;
  draft_message: string;
  final_message: string | null;
  ai_rationale: string | null;
  created_at: string;
  draft_digest: string;
  final_digest?: string | null;
  action_state?: "PENDING_REVIEW" | "AWAITING_MANUAL_ACTION" | "REJECTED" | "SUPERSEDED";
  approved_at?: string | null;
  approved_by_uuid?: string | null;
}

export interface SourcingActionEvent {
  id: string;
  event_type: string;
  source: "USER_REPORTED" | string;
  verification_status: "UNVERIFIED" | string;
  occurred_at: string;
  linkedin_lead_id: string;
  approval_id: string | null;
}

interface SourcingLeadSummary {
  linkedin_lead_id: string;
  lead_full_name: string | null;
  lead_title: string | null;
  lead_company: string | null;
  lead_pack_candidate: string | null;
  lead_score: number | null;
}

export interface SourcingOutcome extends SourcingLeadSummary {
  id: string;
  outcome: string;
  created_at: string;
  scheduled_at: string | null;
  outcome_notes: string | null;
  notes?: string | null;
  calendar_event_id: string | null;
  call_scheduled_at?: string | null;
}

export interface SourcingSnapshot {
  lead: SourcingLead;
  attempts: SourcingAttempt[];
  conversations: SourcingConversation[];
  approvals: SourcingApproval[];
  research_evidence?: SourcingResearchEvidence[];
}

export interface SourcingResearchEvidence {
  id: string;
  evidence_type: string;
  evidence_id: string;
  signal_hash: string;
  provider?: string | null;
  model?: string | null;
  prompt_version?: string | null;
  schema_version?: string | null;
  recommendation?: string | null;
  qualification_hypothesis?: string | null;
  verification_status: string;
  execution_id: string;
  correlation_id: string;
  observed_at: string;
  evidence_payload?: Record<string, unknown>;
  created_at: string;
  import_batch_id?: string | null;
}

export interface SourcingDashboard {
  total_leads: number;
  invites_sent: number;
  acceptances: number;
  acceptance_rate: number;
  active_conversations: number;
  booked_calls: number;
  converted_opportunities: number;
  pending_approvals: number;
  new_leads_7d?: number;
  accepted_7d?: number;
  booked_7d?: number;
  by_status: Record<string, number>;
  by_pack: Record<string, number>;
  segments_performance: Record<string, { invites: number; accepts: number; acceptance_rate: number }>;
  active_conversations_list: (Omit<SourcingLead, "id"> & {
    lead_id: string;
    id?: string;
    last_message_at: string | null;
  })[];
  pending_approvals_list: (SourcingLeadSummary & {
    approval_id: string;
    ai_rationale: string | null;
    draft_message: string;
  })[];
}

export interface InviteTemplate {
  id: string;
  template_name: string;
  display_name: string | null;
  description: string | null;
  template_text: string;
  template_type: string;
  target_pack: string | null;
  is_active: boolean;
  is_default: boolean;
  times_sent: number;
  times_accepted: number;
  weight: number;
}

export interface KnowledgeEntry {
  id: string;
  title: string;
  category: string;
  content: unknown;
  target_pack: string | null;
  priority: number;
}
