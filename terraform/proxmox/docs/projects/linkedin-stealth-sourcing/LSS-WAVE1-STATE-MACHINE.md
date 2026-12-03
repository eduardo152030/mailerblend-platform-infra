# LSS Wave 1 lifecycle state machine

**Status:** implemented locally in migration 28 and CRMAPI; not deployed or production-accepted.
Legacy `linkedin_leads.status` remains for read compatibility, not as an oversized target enum.

```mermaid
flowchart LR
  subgraph Draft_and_approval
    P[PROPOSED / PENDING_REVIEW] --> A[APPROVED]
    P --> R[REJECTED]
    A --> W[AWAITING_MANUAL_ACTION]
  end
  subgraph Manual_action
    N[NOT_READY] --> W
    W --> U[USER_REPORTED_SENT / UNVERIFIED]
    U --> V[EXTERNALLY_VERIFIED_SENT / authorized proof only]
  end
  subgraph Relationship_and_qualification
    NONE[NONE] --> ACC[ACCEPTED] --> REP[REPLIED]
    UNQ[UNQUALIFIED] --> Q[QUALIFIED]
    UNQ --> D[DISQUALIFIED] --> UNQ
    Q --> D
  end
  subgraph Meeting_and_opportunity
    MN[NONE] --> B[BOOKED] --> C[CANCELLED] --> B
    ON[NONE] --> CV[CONVERTED] --> CL[CLOSED]
  end
```

| Dimension | Allowed writer | Transition controls |
|---|---|---|
| Draft/approval | Authenticated LinkedIn editor | Exact current SHA-256 digest; row lock; one decision; final content gets its own digest |
| Manual action | Approval/report system paths; provider only for external verification | Approval cannot set sent; user report is UNVERIFIED; provider cannot create approval |
| Relationship | Human editor or future authorized provider evidence | NONE→ACCEPTED→REPLIED, optimistic version |
| Qualification | Human editor | UNQUALIFIED↔review states, versioned and attributed |
| Research | Authorized internal system only | RESEARCH_REQUIRED→RESEARCHING→RESEARCHED/FAILED; retry re-enters RESEARCHING |
| Meeting | Future authorized Cal.com provider only | NONE→BOOKED↔CANCELLED/reschedule semantics; no human direct shortcut |
| Opportunity | Future conversion system only | NONE→CONVERTED→CLOSED; no public Wave 1 shortcut |

Every public human transition requires `expected_version`. Invalid/stale transitions return 409;
wrong authority returns 403. Direct `LeadPatch.status` and conversation `SENT` writes are rejected.
The later #207/#208/#228/#229 issues retain their UI/provider/conversion acceptance scope.

## Review invariants

MESSAGE drafts require ACCEPTED/REPLIED; INVITE drafts require NONE. QUALIFIED requires
REPLIED, BOOKED requires QUALIFIED, and CONVERTED requires QUALIFIED+BOOKED. Lifecycle
idempotency replays return current state without new events. Approve/reject races yield
one decision. Only AUTHORIZED_PROVIDER evidence can produce externally verified state.
