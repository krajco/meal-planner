import { afterEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { App } from "./App";

afterEach(() => vi.unstubAllGlobals());

describe("App", () => {
  it("vykreslí nadpis a navigáciu", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {})));
    render(<App />);
    expect(screen.getByRole("heading", { level: 1, name: "Meal Planner" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Recepty/ })).toBeInTheDocument();
  });

  it("zobrazí OK pri úspešnej odpovedi /health", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ ok: true, json: async () => ({ status: "ok" }) }),
    );
    render(<App />);
    expect(await screen.findByText("Backend funguje")).toBeInTheDocument();
  });

  it("zobrazí chybu pri zlyhaní fetch", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("sieť")));
    render(<App />);
    expect(await screen.findByText("Backend nie je dostupný")).toBeInTheDocument();
  });
});
