import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { api, apiBaseUrl, ApiError } from "./api.ts";

const realFetch = globalThis.fetch;
afterEach(() => {
  globalThis.fetch = realFetch;
});

function stubFetch(reply: () => Response | Promise<Response>) {
  const calls: { url: string; init: RequestInit }[] = [];
  globalThis.fetch = (async (url: string | URL | Request, init: RequestInit = {}) => {
    calls.push({ url: String(url), init });
    return reply();
  }) as typeof fetch;
  return calls;
}

test("a 204 reply resolves without parsing a body", async () => {
  const calls = stubFetch(() => new Response(null, { status: 204 }));
  assert.equal(await api.revokeAgentKey("key-1"), undefined);
  assert.equal(calls[0].init.method, "DELETE");
  assert.match(calls[0].url, /\/agent-keys\/key-1$/);
});

test("an API error keeps its message, code, status and request id", async () => {
  stubFetch(() =>
    Response.json(
      { error: { code: "INVALID_STATE", message: "Already approved.", request_id: "req-9" } },
      { status: 409 }
    )
  );
  await assert.rejects(api.approveProposal("p1", "ok"), (err: unknown) => {
    assert.ok(err instanceof ApiError);
    assert.equal(err.message, "Already approved.");
    assert.equal(err.code, "INVALID_STATE");
    assert.equal(err.status, 409);
    assert.equal(err.requestId, "req-9");
    return true;
  });
});

test("a non-JSON error page reports the status, not a parse error", async () => {
  stubFetch(() => new Response("<html>Bad gateway</html>", { status: 502 }));
  await assert.rejects(api.listProposals(), { message: "AgentWallet API returned 502." });
});

test("an unreachable API gives a plain explanation", async () => {
  stubFetch(() => Promise.reject(new TypeError("fetch failed")));
  await assert.rejects(api.getActivePolicy(), (err: unknown) => {
    assert.ok(err instanceof ApiError);
    assert.equal(err.status, 0);
    assert.match(err.message, /Can't reach the AgentWallet API/);
    return true;
  });
});

test("runAgent posts the field names the API expects", async () => {
  const calls = stubFetch(() => Response.json({}));
  await api.runAgent({
    policyId: "pol-1",
    request: "buy paper",
    runId: "run-1",
    provider: "ollama",
    agentKeyId: "key-1",
    itemId: "paper-a4-ream",
    quantity: 2,
  });
  assert.match(calls[0].url, /\/agent\/runs$/);
  assert.deepEqual(JSON.parse(String(calls[0].init.body)), {
    policy_id: "pol-1",
    request: "buy paper",
    run_id: "run-1",
    provider: "ollama",
    agent_key_id: "key-1",
    catalog_item_id: "paper-a4-ream",
    quantity: 2,
  });
});

test("every call sends the sign-in cookie", async () => {
  const calls = stubFetch(() => Response.json([]));
  await api.listProposals();
  assert.equal(calls[0].init.credentials, "include");
});

test("the API is called on the page's own host, or the browser drops the cookie", () => {
  const local = "http://localhost:8000/api/v1";
  assert.equal(apiBaseUrl(local, "127.0.0.1"), "http://127.0.0.1:8000/api/v1");
  assert.equal(apiBaseUrl("http://127.0.0.1:8000/api/v1/", "localhost"), local);
  assert.equal(apiBaseUrl(local, "localhost"), local);
  assert.equal(apiBaseUrl(local, undefined), local);
});

test("a deployed API address is left alone", () => {
  const deployed = "https://api.example.com/api/v1";
  assert.equal(apiBaseUrl(deployed, "localhost"), deployed);
  assert.equal(apiBaseUrl("http://localhost:8000/api/v1", "app.example.com"), "http://localhost:8000/api/v1");
});

test("signing in posts only the password", async () => {
  const calls = stubFetch(() => Response.json({ id: "u1" }));
  await api.login("secret");
  assert.match(calls[0].url, /\/auth\/login$/);
  assert.deepEqual(JSON.parse(String(calls[0].init.body)), { password: "secret" });
});

test("the purchase list goes past the first page, so an old one that waits is not lost", async () => {
  const pages = [Array.from({ length: 100 }, (_, i) => ({ id: `p${i}` })), [{ id: "p99" }, { id: "p100" }]];
  const calls = stubFetch(() => Response.json(pages[calls.length - 1]));
  const proposals = await api.listProposals();
  assert.deepEqual(calls.map(({ url }) => url.split("/proposals")[1]), ["?limit=100&offset=0", "?limit=100&offset=100"]);
  // A purchase made between the two calls moves the list, so the same one can come twice
  assert.equal(proposals.length, 101);
});
