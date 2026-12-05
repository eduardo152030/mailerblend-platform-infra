import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import LeadDetailOverview from "./LeadDetailOverview";

describe("lead research evidence", () => {
  it("renders provenance and keeps the recommendation explicitly hypothetical", () => {
    render(<LeadDetailOverview
      lead={{ id: "lead-1", full_name: "Synthetic" }}
      attempts={[]} conversations={[]} approvals={[]}
      researchEvidence={[{
        id: "evidence-1", evidence_type: "PLACES", evidence_id: "places-001",
        signal_hash: "026a080ea29b1872", provider: "QA_PLACES_MOCK", model: "gemma-4-26b",
        verification_status: "HYPOTHESIS", execution_id: "execution-1", correlation_id: "correlation-1",
        observed_at: "2026-12-05T00:00:00Z", created_at: "2026-12-05T00:00:00Z",
        recommendation: "Synthetic recommendation", qualification_hypothesis: "REPUTATION_REVIEW",
      }]}
    />);
    expect(screen.getByText(/Research y evidencia/)).toBeInTheDocument();
    expect(screen.getByText("HYPOTHESIS")).toBeInTheDocument();
    expect(screen.getByText(/QA_PLACES_MOCK/)).toBeInTheDocument();
    expect(screen.getByText("Synthetic recommendation")).toBeInTheDocument();
  });
});
