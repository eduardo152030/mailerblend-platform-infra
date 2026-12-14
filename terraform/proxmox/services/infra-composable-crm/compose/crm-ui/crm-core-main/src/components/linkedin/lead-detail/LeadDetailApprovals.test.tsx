import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SourcingApproval, SourcingLead } from "@/lib/linkedin-contracts";
import LeadDetailApprovals from "./LeadDetailApprovals";
import { linkedinSourcing } from "@/lib/api";

vi.mock("@/lib/api", () => ({ linkedinSourcing: {
  approvals: { approve: vi.fn(), reject: vi.fn() }, actions: { report: vi.fn() },
} }));

const approveMock = vi.mocked(linkedinSourcing.approvals.approve);
const rejectMock = vi.mocked(linkedinSourcing.approvals.reject);
const reportMock = vi.mocked(linkedinSourcing.actions.report);
const clipboard = vi.fn().mockResolvedValue(undefined);

const lead: SourcingLead = {
  id: "10000000-0000-4000-8000-000000000001",
  full_name: "Synthetic Person", title: "CTO", company: "Synthetic Company",
  location: "Madrid", pack_candidate: "GUARDIAN",
  linkedin_url: "https://www.linkedin.com/in/synthetic-person",
};
const approval: SourcingApproval = {
  id: "20000000-0000-4000-8000-000000000001", approved: null,
  draft_message: "Synthetic proposal", final_message: null,
  ai_rationale: "Synthetic evidence rationale", created_at: "2026-12-04T12:00:00Z",
  draft_digest: "a".repeat(64), action_state: "PENDING_REVIEW",
};
const approved: SourcingApproval = {
  ...approval, approved: true, action_state: "AWAITING_MANUAL_ACTION",
  final_message: "Synthetic proposal",
};
const event = {
  id: "30000000-0000-4000-8000-000000000001", event_type: "USER_REPORTED_SENT",
  source: "USER_REPORTED", verification_status: "UNVERIFIED",
  occurred_at: "2026-12-04T12:30:00Z", linkedin_lead_id: lead.id, approval_id: approval.id,
};

function renderWorkspace(value = approval) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  return render(<QueryClientProvider client={client}>
    <LeadDetailApprovals lead={lead} approvals={[value]} />
  </QueryClientProvider>);
}

beforeEach(() => {
  vi.clearAllMocks();
  Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText: clipboard } });
  approveMock.mockImplementation(async (_id, data) => ({
    ...approved, final_message: String(data.final_message),
  }));
  rejectMock.mockImplementation(async () => ({ ...approval, approved: false, action_state: "REJECTED" }));
  reportMock.mockResolvedValue(event);
});
afterEach(cleanup);

describe("human approval workspace", () => {
  it("inspects evidence, edits, approves exact content, copies and reports manually", async () => {
    renderWorkspace();
    expect(screen.getByText("Synthetic evidence rationale")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Texto final para revisión humana"), {
      target: { value: "Exact edited synthetic text" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Aprobar contenido exacto" }));
    await waitFor(() => expect(approveMock).toHaveBeenCalledWith(approval.id, {
      expected_draft_digest: approval.draft_digest,
      final_message: "Exact edited synthetic text",
      human_note: "Decisión humana desde el workspace LSS",
    }));
    expect(await screen.findByText("AWAITING_MANUAL_ACTION.", { exact: false })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Copiar texto aprobado" }));
    await waitFor(() => expect(clipboard).toHaveBeenCalledWith("Exact edited synthetic text"));
    const profile = screen.getByRole("link", { name: "Abrir perfil" });
    expect(profile).toHaveAttribute("href", lead.linkedin_url);
    expect(profile).toHaveAttribute("rel", "noopener noreferrer");
    fireEvent.click(screen.getByRole("button", { name: "Registrar acción realizada" }));
    expect(await screen.findByRole("status")).toHaveTextContent("USER_REPORTED/UNVERIFIED");
    expect(reportMock).toHaveBeenCalledWith(expect.objectContaining({
      linkedin_lead_id: lead.id, approval_id: approval.id,
      idempotency_key: expect.stringMatching(new RegExp(`^approval:${approval.id}:user-reported:`)),
    }));
    expect(reportMock.mock.calls[0][0]).not.toHaveProperty("source");
    expect(reportMock.mock.calls[0][0]).not.toHaveProperty("verification_status");
  });

  it("rejects the exact draft without approving or reporting", async () => {
    renderWorkspace();
    fireEvent.click(screen.getByRole("button", { name: "Rechazar" }));
    await waitFor(() => expect(rejectMock).toHaveBeenCalledWith(approval.id, expect.objectContaining({
      expected_draft_digest: approval.draft_digest, final_message: null,
    })));
    expect(approveMock).not.toHaveBeenCalled();
    expect(reportMock).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Copiar texto aprobado" })).not.toBeInTheDocument();
  });

  it("shows a stale-content API failure without creating an approved state", async () => {
    approveMock.mockRejectedValue(new Error("API 409: Stale draft content"));
    renderWorkspace();
    fireEvent.click(screen.getByRole("button", { name: "Aprobar contenido exacto" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("409");
    expect(screen.queryByRole("button", { name: "Registrar acción realizada" })).not.toBeInTheDocument();
    expect(reportMock).not.toHaveBeenCalled();
  });

  it("disables approval while pending and prevents double submit", async () => {
    let resolve: ((value: SourcingApproval) => void) | undefined;
    approveMock.mockImplementation(() => new Promise((done) => { resolve = done; }));
    renderWorkspace();
    const button = screen.getByRole("button", { name: "Aprobar contenido exacto" });
    await waitFor(() => expect(button).toBeEnabled());
    fireEvent.click(button);
    await waitFor(() => expect(approveMock).toHaveBeenCalledTimes(1));
    expect(button).toBeDisabled();
    fireEvent.click(button);
    expect(approveMock).toHaveBeenCalledTimes(1);
    resolve!(approved);
    await waitFor(() => expect(screen.queryByRole("button", { name: "Aprobar contenido exacto" })).not.toBeInTheDocument());
  });

  it("generates a fresh attempt key after reload so a corrected report can be re-sent", async () => {
    renderWorkspace(approved);
    fireEvent.click(screen.getByRole("button", { name: "Registrar acción realizada" }));
    await screen.findByRole("status");
    cleanup();
    renderWorkspace(approved);
    fireEvent.click(screen.getByRole("button", { name: "Registrar acción realizada" }));
    await screen.findByRole("status");
    expect(reportMock.mock.calls[0][0].idempotency_key).not.toBe(reportMock.mock.calls[1][0].idempotency_key);
    expect(reportMock).toHaveBeenCalledTimes(2);
  });
});
