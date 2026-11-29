import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, render, screen, waitFor } from "@testing-library/react";
import { AuthProvider } from "./AuthProvider";
import type { LoginResult } from "./AuthProvider";
import { useAuth } from "../../hooks/useAuth";
import { getShoppingSettings } from "../../services/profileApi";

const ME = { username: "u", role: "USER", display_name: "U" };

function json(body: unknown, status = 200, headers: Record<string, string> = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });
}

let ctx: ReturnType<typeof useAuth>;
function Probe() {
  ctx = useAuth();
  return (
    <div>
      <span data-testid="status">{ctx.status}</span>
      <span data-testid="user">{ctx.user?.username ?? "-"}</span>
    </div>
  );
}

function setup(fetchMock: ReturnType<typeof vi.fn>) {
  vi.stubGlobal("fetch", fetchMock);
  return render(
    <AuthProvider>
      <Probe />
    </AuthProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
});
afterEach(() => vi.unstubAllGlobals());

describe("AuthProvider", () => {
  it("pri štarte volá getMe a nastaví authenticated", async () => {
    const fetchMock = vi.fn().mockResolvedValue(json(ME));
    setup(fetchMock);
    expect(screen.getByTestId("status")).toHaveTextContent("loading");
    await waitFor(() => expect(screen.getByTestId("status")).toHaveTextContent("authenticated"));
    expect(screen.getByTestId("user")).toHaveTextContent("u");
    expect(fetchMock.mock.calls[0][0]).toBe("/api/v1/auth/me");
    expect(fetchMock.mock.calls[0][1].credentials).toBe("same-origin");
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });

  it("401 z getMe -> anonymous", async () => {
    setup(vi.fn().mockResolvedValue(json({ error: { code: "not_authenticated", message: "" } }, 401)));
    await waitFor(() => expect(screen.getByTestId("status")).toHaveTextContent("anonymous"));
  });

  it("login úspech nastaví používateľa a nič neukladá do úložiska", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(json({ error: { code: "not_authenticated", message: "" } }, 401))
      .mockResolvedValueOnce(json(ME));
    setup(fetchMock);
    await waitFor(() => expect(screen.getByTestId("status")).toHaveTextContent("anonymous"));
    let result: LoginResult | undefined;
    await act(async () => {
      result = await ctx.login({ username: "u", password: "p" });
    });
    expect(result).toEqual({ ok: true });
    expect(screen.getByTestId("status")).toHaveTextContent("authenticated");
    expect(fetchMock.mock.calls[1][1].credentials).toBe("same-origin");
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });

  it.each([
    [401, {}, "Nesprávne používateľské meno alebo heslo."],
    [429, { "Retry-After": "600" }, "Príliš veľa pokusov. Skúste to znova o 10 min."],
    [429, { "Retry-After": "61" }, "Príliš veľa pokusov. Skúste to znova o 2 min."],
  ])("login chyba %i -> správa", async (status, headers, message) => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(json({ error: { code: "not_authenticated", message: "" } }, 401))
      .mockResolvedValueOnce(json({ error: { code: "x", message: "" } }, status, headers));
    setup(fetchMock);
    await waitFor(() => expect(screen.getByTestId("status")).toHaveTextContent("anonymous"));
    let result: LoginResult | undefined;
    await act(async () => {
      result = await ctx.login({ username: "u", password: "p" });
    });
    expect(result).toEqual({ ok: false, message });
    expect(screen.getByTestId("status")).toHaveTextContent("anonymous");
  });

  it("sieťová chyba pri logine -> správa o nedostupnom serveri", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(json({ error: { code: "not_authenticated", message: "" } }, 401))
      .mockRejectedValueOnce(new TypeError("fail"));
    setup(fetchMock);
    await waitFor(() => expect(screen.getByTestId("status")).toHaveTextContent("anonymous"));
    let result: LoginResult | undefined;
    await act(async () => {
      result = await ctx.login({ username: "u", password: "p" });
    });
    expect(result).toEqual({ ok: false, message: "Server nie je dostupný. Skúste to neskôr." });
  });

  it("logout prepne na anonymous", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(json(ME))
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    setup(fetchMock);
    await waitFor(() => expect(screen.getByTestId("status")).toHaveTextContent("authenticated"));
    await act(async () => {
      await ctx.logout();
    });
    expect(screen.getByTestId("status")).toHaveTextContent("anonymous");
    expect(screen.getByTestId("user")).toHaveTextContent("-");
    expect(fetchMock.mock.calls[1][1].method).toBe("POST");
  });

  it("401 z iného API volania prepne stav na anonymous", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(json(ME))
      .mockResolvedValueOnce(json({ error: { code: "not_authenticated", message: "" } }, 401));
    setup(fetchMock);
    await waitFor(() => expect(screen.getByTestId("status")).toHaveTextContent("authenticated"));
    await act(async () => {
      await getShoppingSettings().catch(() => undefined);
    });
    expect(screen.getByTestId("status")).toHaveTextContent("anonymous");
    expect(screen.getByTestId("user")).toHaveTextContent("-");
  });
});
