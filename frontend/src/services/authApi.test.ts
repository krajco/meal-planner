import { afterEach, describe, expect, it, vi } from "vitest";
import { getMe, login, logout } from "./authApi";
import { ApiError } from "./http";
import { getShoppingSettings, updateProfile } from "./profileApi";

const sources = import.meta.glob(["/src/**/*.ts", "/src/**/*.tsx", "!/src/**/*.test.*"], {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

function jsonResponse(body: unknown, status = 200, headers: Record<string, string> = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });
}

afterEach(() => vi.unstubAllGlobals());

describe("authApi", () => {
  it("login posiela JSON telo, credentials a Content-Type", async () => {
    const me = { username: "u", role: "USER", display_name: "U" };
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(me));
    vi.stubGlobal("fetch", fetchMock);
    await expect(login({ username: "u", password: "x" })).resolves.toEqual(me);
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/v1/auth/login");
    expect(init.method).toBe("POST");
    expect(init.credentials).toBe("same-origin");
    expect(init.headers).toEqual({ "Content-Type": "application/json" });
    expect(JSON.parse(init.body)).toEqual({ username: "u", password: "x" });
  });

  it("GET a logout neposielajú Content-Type ani telo; 204 vráti undefined", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ username: "u", role: "USER", display_name: "U" }))
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);
    await getMe();
    await expect(logout()).resolves.toBeUndefined();
    for (const [, init] of fetchMock.mock.calls) {
      expect(init.headers).toBeUndefined();
      expect(init.body).toBeUndefined();
      expect(init.credentials).toBe("same-origin");
    }
  });

  it("mapuje chybu 401 na ApiError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse({ error: { code: "invalid_credentials", message: "m" } }, 401),
      ),
    );
    const err = await login({ username: "u", password: "x" }).catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status: 401, code: "invalid_credentials" });
  });

  it("mapuje 429 s Retry-After", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse({ error: { code: "too_many_attempts", message: "m" } }, 429, {
          "Retry-After": "120",
        }),
      ),
    );
    const err = await login({ username: "u", password: "x" }).catch((e) => e);
    expect(err).toMatchObject({ status: 429, code: "too_many_attempts", retryAfterSeconds: 120 });
  });

  it("mapuje 422 na fieldErrors", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse({ detail: [{ loc: ["body", "display_name"], msg: "príliš krátke" }] }, 422),
      ),
    );
    const err = await updateProfile({ display_name: "" }).catch((e) => e);
    expect(err).toMatchObject({
      status: 422,
      code: "validation_error",
      fieldErrors: { display_name: "príliš krátke" },
    });
  });

  it("sieťová chyba -> ApiError so statusom 0", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fail")));
    const err = await getShoppingSettings().catch((e) => e);
    expect(err).toMatchObject({ status: 0, code: "network_error" });
  });
});

describe("zdrojový kód", () => {
  it("nepoužíva úložisko prehliadača ani document.cookie", () => {
    const forbidden = ["local" + "Storage", "session" + "Storage", "document." + "cookie", "indexed" + "DB"];
    const files = Object.keys(sources);
    expect(files.length).toBeGreaterThan(5);
    for (const file of files) {
      for (const word of forbidden) {
        expect(sources[file].includes(word), `${file} obsahuje ${word}`).toBe(false);
      }
    }
  });
});
