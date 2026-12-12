import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, apiRequest, buildQuery, setCsrfToken } from "./client";

function mockFetch(status: number, body: unknown) {
  const fetchMock = vi.fn().mockImplementation(async () => new Response(JSON.stringify(body), { status }));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

afterEach(() => {
  vi.unstubAllGlobals();
  setCsrfToken(null);
});

describe("buildQuery", () => {
  it("skips empty values", () => {
    expect(buildQuery({ q: "react", city: "", page: 2, source: undefined, x: null })).toBe("?q=react&page=2");
    expect(buildQuery({})).toBe("");
  });
});

describe("apiRequest", () => {
  it("unwraps the data envelope", async () => {
    mockFetch(200, { data: [1, 2], meta: { total: 2 } });
    await expect(apiRequest<number[]>("/jobs")).resolves.toEqual({ data: [1, 2], meta: { total: 2 } });
  });

  it("throws ApiError with the backend error code", async () => {
    mockFetch(404, { error: { code: "not_found", message: "Job not found." } });
    const error = await apiRequest("/jobs/1").catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 404, code: "not_found", message: "Job not found." });
  });

  it("sends the CSRF token on unsafe requests only", async () => {
    const fetchMock = mockFetch(200, { data: {} });
    setCsrfToken("token-123");

    await apiRequest("/jobs/sync", { method: "POST", body: {} });
    await apiRequest("/jobs");

    const [, postInit] = fetchMock.mock.calls[0]!;
    const [, getInit] = fetchMock.mock.calls[1]!;
    expect(postInit.headers["X-CSRF-Token"]).toBe("token-123");
    expect(getInit.headers["X-CSRF-Token"]).toBeUndefined();
  });

  it("reports an unreachable backend clearly", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    await expect(apiRequest("/jobs")).rejects.toMatchObject({ code: "network_error" });
  });
});

describe("apiRequest with FormData", () => {
  it("sends the form as-is (browser sets the multipart boundary) with the CSRF header", async () => {
    const fetchMock = mockFetch(201, { data: { ok: true } });
    setCsrfToken("token-123");
    const form = new FormData();
    form.append("file", new Blob(["%PDF-"], { type: "application/pdf" }), "cv.pdf");

    await apiRequest("/profile/cv", { method: "POST", body: form });

    const [, init] = fetchMock.mock.calls[0]!;
    expect(init.body).toBe(form);
    expect(init.headers["Content-Type"]).toBeUndefined();
    expect(init.headers["X-CSRF-Token"]).toBe("token-123");
  });
});
