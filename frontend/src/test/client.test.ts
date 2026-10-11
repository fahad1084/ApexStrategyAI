import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, request, toApiError } from "../api/client";

function mockFetch(status: number, body: unknown, ok = status < 400) {
  return vi.fn().mockResolvedValue({ ok, status, json: () => Promise.resolve(body) } as Response);
}

afterEach(() => vi.unstubAllGlobals());

describe("API client", () => {
  it("returns parsed JSON on success and builds query strings", async () => {
    const f = mockFetch(200, { seasons: [2023] });
    vi.stubGlobal("fetch", f);
    const data = await request<{ seasons: number[] }>("/events", { query: { season: 2023, event: undefined } });
    expect(data.seasons).toEqual([2023]);
    expect(String(f.mock.calls[0][0])).toMatch(/\/events\?season=2023$/);
  });

  it("maps a 503 error body to a setup ApiError with hint and request id", async () => {
    vi.stubGlobal("fetch", mockFetch(503, {
      error: { code: "model_unavailable", message: "Model artifacts missing", hint: "Run train_model.py", request_id: "abc" },
    }));
    const err = (await request("/model/metrics").catch((e) => e)) as ApiError;
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(503);
    expect(err.code).toBe("model_unavailable");
    expect(err.hint).toBe("Run train_model.py");
    expect(err.requestId).toBe("abc");
    expect(err.isSetupProblem).toBe(true);
  });

  it("appends validation details for 422 responses", async () => {
    vi.stubGlobal("fetch", mockFetch(422, {
      error: { code: "validation_error", message: "Request parameters are invalid", details: [{ loc: ["body", "target_lap"], msg: "too small" }] },
    }));
    const err = (await request("/predictions/lap-time", { method: "POST", body: {} }).catch((e) => e)) as ApiError;
    expect(err.message).toContain("target_lap too small");
    expect(err.isSetupProblem).toBe(false);
  });

  it("handles non-JSON error bodies", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 500, json: () => Promise.reject(new Error("x")) }));
    const err = (await request("/health").catch((e) => e)) as ApiError;
    expect(err.message).toBe("Request failed with status 500");
    expect(err.code).toBe("unknown_error");
  });

  it("turns network failures into an actionable error", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const err = (await request("/health").catch((e) => e)) as ApiError;
    expect(err.code).toBe("network_error");
    expect(err.hint).toMatch(/uvicorn/);
  });

  it("wraps unknown errors", () => {
    expect(toApiError(new Error("boom")).message).toBe("boom");
  });
});
