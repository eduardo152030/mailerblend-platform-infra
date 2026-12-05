import { beforeEach, describe, expect, it, vi } from "vitest";
import { linkedinSourcing } from "./api";
import { crmFetch } from "./crm-session";

vi.mock("./crm-session", () => ({ crmFetch: vi.fn() }));
const fetchMock = vi.mocked(crmFetch);

function options(index = 0) {
  return fetchMock.mock.calls[index][1] as RequestInit & { headers: Record<string, string> };
}

describe("LinkedIn human import idempotency", () => {
  beforeEach(() => {
    fetchMock.mockReset();
    fetchMock.mockImplementation(() => Promise.resolve(new Response(JSON.stringify({ successful: 1 }), { status: 200 })));
  });

  it("reuses the key for an exact retry and changes it for a different payload", async () => {
    const data = { auto_classify: false, leads: [{ linkedin_url: "https://www.linkedin.com/in/synthetic", full_name: "Synthetic" }] };
    await linkedinSourcing.leads.import(data);
    const first = options().headers["Idempotency-Key"];
    await linkedinSourcing.leads.import(data);
    expect(options().headers["Idempotency-Key"]).toBe(first);
    await linkedinSourcing.leads.import({ ...data, auto_classify: true });
    expect(options(2).headers["Idempotency-Key"]).not.toBe(first);
    expect(first.length).toBeGreaterThanOrEqual(8);
  });
});
