import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { SettingsPage } from "./SettingsPage";
import type { ShoppingSettings } from "../../types/profile";

const PROFILE = { display_name: "Meno", avatar_url: null, updated_at: "2026-01-15T11:30:00Z" };
const SHOP: ShoppingSettings = {
  street: "Ulica 1",
  city: "Mesto",
  district: "Časť",
  postal_code: null,
  country_code: "SK",
  latitude: null,
  longitude: null,
  delivery_notes: "Zvonček vľavo",
  purchase_mode: "both",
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

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

let fetchMock: ReturnType<typeof vi.fn>;
beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

function routeGets() {
  fetchMock.mockImplementation((url: string, init: RequestInit) => {
    if (init.method === "GET" && url.endsWith("/profile/shopping-settings")) return Promise.resolve(json(SHOP));
    if (init.method === "GET" && url.endsWith("/profile")) return Promise.resolve(json(PROFILE));
    if (init.method === "PATCH" && url.endsWith("/profile"))
      return Promise.resolve(json({ ...PROFILE, ...JSON.parse(init.body as string) }));
    return Promise.reject(new Error("unexpected"));
  });
}

describe("SettingsPage", () => {
  it("načíta a zobrazí profil a nákupné nastavenia", async () => {
    routeGets();
    render(<SettingsPage />);
    expect(screen.getByRole("heading", { name: "Nastavenia" })).toBeInTheDocument();
    expect(await screen.findByLabelText("Zobrazované meno")).toHaveValue("Meno");
    expect(screen.getByLabelText("Ulica a číslo domu")).toHaveValue("Ulica 1");
    expect(screen.getByLabelText("Inštrukcie k doručeniu")).toHaveValue("Zvonček vľavo");
    expect(screen.getByLabelText("Spôsob nákupu")).toHaveValue("both");
    const gets = fetchMock.mock.calls.map((c) => [c[0], c[1].method, c[1].credentials]);
    expect(gets).toContainEqual(["/api/v1/profile", "GET", "same-origin"]);
    expect(gets).toContainEqual(["/api/v1/profile/shopping-settings", "GET", "same-origin"]);
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });

  it("uloží zmenu mena PATCH-om iba s display_name", async () => {
    routeGets();
    render(<SettingsPage />);
    const input = await screen.findByLabelText("Zobrazované meno");
    fireEvent.change(input, { target: { value: "Nové meno" } });
    fireEvent.click(screen.getByRole("button", { name: "Uložiť profil" }));
    await screen.findByText("Uložené");
    const patch = fetchMock.mock.calls.find((c) => c[1].method === "PATCH")!;
    expect(patch[0]).toBe("/api/v1/profile");
    expect(JSON.parse(patch[1].body)).toEqual({ display_name: "Nové meno" });
    expect(input).toHaveValue("Nové meno");
  });

  it("prázdne meno sa neodošle a zobrazí chybu pri poli", async () => {
    routeGets();
    render(<SettingsPage />);
    const input = await screen.findByLabelText("Zobrazované meno");
    fireEvent.change(input, { target: { value: "  " } });
    fireEvent.click(screen.getByRole("button", { name: "Uložiť profil" }));
    await waitFor(() => expect(input).toHaveAttribute("aria-invalid", "true"));
    expect(input).toHaveAccessibleDescription(/1 až 128/);
    expect(fetchMock.mock.calls.some((c) => c[1].method === "PATCH")).toBe(false);
  });

  it("422 pri profile sa zobrazí pri poli", async () => {
    routeGets();
    render(<SettingsPage />);
    const input = await screen.findByLabelText("Zobrazované meno");
    fetchMock.mockResolvedValueOnce(json({ detail: [{ loc: ["body", "display_name"], msg: "x" }] }, 422));
    fireEvent.change(input, { target: { value: "Iné" } });
    fireEvent.click(screen.getByRole("button", { name: "Uložiť profil" }));
    await waitFor(() => expect(input).toHaveAttribute("aria-invalid", "true"));
  });

  it("chyba siete pri načítaní -> alert a opakovanie", async () => {
    fetchMock.mockRejectedValue(new TypeError("x"));
    render(<SettingsPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Nastavenia sa nepodarilo načítať.");
    routeGets();
    fireEvent.click(screen.getByRole("button", { name: "Skúsiť znova" }));
    expect(await screen.findByLabelText("Zobrazované meno")).toHaveValue("Meno");
  });
});
