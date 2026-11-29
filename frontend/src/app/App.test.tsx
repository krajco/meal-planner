import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { App } from "./App";

const ME = { username: "patrik", role: "USER", display_name: "Patrik" };
const PROFILE = { display_name: "Patrik", avatar_url: null, updated_at: null };
const SHOPPING = {
  street: "Ulica 1",
  city: "Mesto",
  district: "Mestská časť",
  postal_code: null,
  country_code: "SK",
  latitude: null,
  longitude: null,
  delivery_notes: null,
  purchase_mode: "delivery",
  search_radius_km: 5,
  preferred_stores: [],
  excluded_stores: [],
  max_stores: 3,
  min_net_saving_for_extra_store: "2.00",
  include_delivery_fee: true,
  include_minimum_order_cost: true,
  include_travel_cost: false,
  updated_at: null,
};

function json(status: number, body: unknown) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: new Headers(),
    json: async () => body,
    text: async () => JSON.stringify(body),
  };
}

interface Opts {
  me?: number;
  health?: "ok" | "fail";
  profile?: number;
}

function mockFetch(opts: Opts = {}) {
  const fn = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? "GET";
    if (url.endsWith("/auth/me")) {
      return Promise.resolve(opts.me === 401 ? json(401, { error: { code: "not_authenticated", message: "x" } }) : json(200, ME));
    }
    if (url.endsWith("/auth/logout")) return Promise.resolve(json(204, null));
    if (url.endsWith("/profile/shopping-settings")) return Promise.resolve(json(200, SHOPPING));
    if (url.endsWith("/profile")) {
      return Promise.resolve(
        opts.profile === 401
          ? json(401, { error: { code: "not_authenticated", message: "x" } })
          : json(200, PROFILE),
      );
    }
    if (url.endsWith("/health") && method === "GET") {
      return opts.health === "fail"
        ? Promise.reject(new Error("sieť"))
        : Promise.resolve(json(200, { status: "ok" }));
    }
    return Promise.reject(new Error(`neočakávané volanie ${url}`));
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

afterEach(() => vi.unstubAllGlobals());

describe("App", () => {
  it("počas zisťovania relácie ukáže Načítavanie…", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {})));
    render(<App />);
    expect(screen.getByRole("status")).toHaveTextContent("Načítavanie…");
  });

  it("anonymný stav ukáže prihlásenie bez navigácie", async () => {
    mockFetch({ me: 401 });
    render(<App />);
    expect(await screen.findByRole("heading", { name: "Prihlásenie" })).toBeInTheDocument();
    expect(screen.queryByRole("navigation")).not.toBeInTheDocument();
  });

  it("prihlásený ukáže navigáciu, meno a stav aplikácie", async () => {
    mockFetch();
    render(<App />);
    expect(await screen.findByText("Prihlásený: Patrik")).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: "Prehľad" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Recepty/ })).toHaveAttribute("aria-disabled", "true");
    expect(screen.getByRole("button", { name: "Odhlásiť sa" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Preskočiť na obsah" })).toBeInTheDocument();
  });

  it("zobrazí OK pri úspešnej odpovedi /health po prihlásení", async () => {
    mockFetch();
    render(<App />);
    expect(await screen.findByText("Backend funguje")).toBeInTheDocument();
  });

  it("zobrazí chybu pri zlyhaní /health po prihlásení", async () => {
    mockFetch({ health: "fail" });
    render(<App />);
    expect(await screen.findByText("Backend nie je dostupný")).toBeInTheDocument();
  });

  it("prepne na Nastavenia a presunie fokus na obsah", async () => {
    mockFetch();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: /Nastavenia/ }));
    expect(screen.getByRole("button", { name: /Nastavenia/ })).toHaveAttribute("aria-current", "page");
    expect(await screen.findByRole("heading", { level: 1, name: "Nastavenia" })).toBeInTheDocument();
    expect(await screen.findByLabelText("Inštrukcie k doručeniu")).toBeInTheDocument();
    expect(screen.getByRole("main")).toHaveFocus();
  });

  it("odhlásenie zavolá POST /auth/logout a vráti prihlásenie", async () => {
    const fetchMock = mockFetch();
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: "Odhlásiť sa" }));
    expect(await screen.findByRole("heading", { name: "Prihlásenie" })).toBeInTheDocument();
    const logoutCall = fetchMock.mock.calls.find(([u]) => String(u).endsWith("/auth/logout"));
    expect(logoutCall?.[1]?.method).toBe("POST");
  });

  it("401 počas používania vráti prihlásenie", async () => {
    mockFetch({ profile: 401 });
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: /Nastavenia/ }));
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: "Prihlásenie" })).toBeInTheDocument(),
    );
    expect(screen.queryByRole("navigation")).not.toBeInTheDocument();
  });

  it("nepoužíva localStorage ani sessionStorage", async () => {
    mockFetch();
    render(<App />);
    await screen.findByText("Prihlásený: Patrik");
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });
});
