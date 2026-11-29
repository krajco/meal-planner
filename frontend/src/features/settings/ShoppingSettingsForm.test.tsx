import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ShoppingSettingsForm, normalizeMoney, parseStores } from "./ShoppingSettingsForm";
import type { ShoppingSettings } from "../../types/profile";

const BASE: ShoppingSettings = {
  street: "Ulica 1",
  city: "Mesto",
  district: "Časť",
  postal_code: null,
  country_code: "SK",
  latitude: null,
  longitude: null,
  delivery_notes: null,
  purchase_mode: "delivery",
  search_radius_km: 5,
  preferred_stores: ["Obchod A", "Obchod B"],
  excluded_stores: ["Obchod C"],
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

function sentBody(call = 0) {
  return JSON.parse(fetchMock.mock.calls[call][1].body as string);
}
function type(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}
function submit() {
  fireEvent.click(screen.getByRole("button", { name: "Uložiť" }));
}

describe("pomocné funkcie", () => {
  it("normalizeMoney bez float", () => {
    expect(normalizeMoney("2,50")).toBe("2.50");
    expect(normalizeMoney("2.5")).toBe("2.50");
    expect(normalizeMoney(" 3 ")).toBe("3.00");
    expect(normalizeMoney("2.555")).toBeNull();
    expect(normalizeMoney("-1")).toBeNull();
    expect(normalizeMoney("abc")).toBeNull();
  });
  it("parseStores", () => {
    expect(parseStores(" A, B ,, C ")).toEqual(["A", "B", "C"]);
    expect(parseStores("")).toEqual([]);
  });
});

describe("ShoppingSettingsForm", () => {
  it("zobrazí hodnoty a všetky polia sú dosiahnuteľné cez label", () => {
    render(<ShoppingSettingsForm initial={{ ...BASE, delivery_notes: "Poschodie 2" }} />);
    expect(screen.getByLabelText("Ulica a číslo domu")).toHaveValue("Ulica 1");
    expect(screen.getByLabelText("Mesto")).toHaveValue("Mesto");
    expect(screen.getByLabelText("Mestská časť")).toHaveValue("Časť");
    expect(screen.getByLabelText("PSČ (voliteľné)")).toHaveValue("");
    expect(screen.getByLabelText("Krajina (kód)")).toHaveValue("SK");
    expect(screen.getByLabelText("Inštrukcie k doručeniu")).toHaveValue("Poschodie 2");
    expect(screen.getByLabelText("Spôsob nákupu")).toHaveValue("delivery");
    expect(screen.getByLabelText("Dosah (km)")).toHaveValue("5");
    expect(screen.getByLabelText("Preferované obchody")).toHaveValue("Obchod A, Obchod B");
    expect(screen.getByLabelText("Vylúčené obchody")).toHaveValue("Obchod C");
    expect(screen.getByLabelText("Maximálny počet obchodov")).toHaveValue("3");
    expect(screen.getByLabelText("Minimálna čistá úspora na ďalší obchod (€)")).toHaveValue("2.00");
    expect(screen.getByLabelText("Poplatok za doručenie")).toBeChecked();
    expect(screen.getByLabelText("Minimálnu objednávku")).toBeChecked();
    expect(screen.getByLabelText("Náklady na cestu")).not.toBeChecked();
    expect(screen.getAllByRole("group").length).toBeGreaterThanOrEqual(3);
  });

  it("zobrazí upozornenie na neúplnú adresu a nezobrazí súradnice", () => {
    render(<ShoppingSettingsForm initial={{ ...BASE, latitude: 1.5, longitude: 2.5 }} />);
    expect(screen.getByText(/Adresa je zatiaľ neúplná\. Doplňte číslo domu a PSČ\./)).toBeInTheDocument();
    expect(screen.queryByText(/1\.5|2\.5/)).not.toBeInTheDocument();
  });

  it("delivery_notes: null -> prázdne pole, počítadlo 0 / 500", () => {
    render(<ShoppingSettingsForm initial={BASE} />);
    expect(screen.getByLabelText("Inštrukcie k doručeniu")).toHaveValue("");
    expect(screen.getByText("0 / 500")).toBeInTheDocument();
    const area = screen.getByLabelText("Inštrukcie k doručeniu");
    expect(area).toHaveAttribute("maxlength", "500");
    expect(area).toHaveAttribute("autocomplete", "off");
    expect(Number(area.getAttribute("rows"))).toBeGreaterThanOrEqual(3);
    expect(area).toHaveAccessibleDescription(/Najviac 500 znakov/);
  });

  it("úprava delivery_notes odošle presne {delivery_notes: text} a aktualizuje počítadlo", async () => {
    fetchMock.mockResolvedValue(json({ ...BASE, delivery_notes: "Brána 1234" }));
    render(<ShoppingSettingsForm initial={BASE} />);
    type("Inštrukcie k doručeniu", "Brána 1234");
    expect(screen.getByText("10 / 500")).toBeInTheDocument();
    submit();
    await screen.findByText("Uložené");
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0][0]).toBe("/api/v1/profile/shopping-settings");
    expect(fetchMock.mock.calls[0][1].method).toBe("PATCH");
    expect(sentBody()).toEqual({ delivery_notes: "Brána 1234" });
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });

  it("vymazanie delivery_notes odošle null", async () => {
    fetchMock.mockResolvedValue(json({ ...BASE, delivery_notes: null }));
    render(<ShoppingSettingsForm initial={{ ...BASE, delivery_notes: "Text" }} />);
    type("Inštrukcie k doručeniu", "");
    submit();
    await screen.findByText("Uložené");
    expect(sentBody()).toEqual({ delivery_notes: null });
  });

  it("bez zmeny sa nič neodošle", async () => {
    render(<ShoppingSettingsForm initial={BASE} />);
    submit();
    await screen.findByText("Žiadne zmeny na uloženie.");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("PATCH obsahuje iba zmenené polia; čiarka v sume -> bodka", async () => {
    fetchMock.mockResolvedValue(
      json({ ...BASE, street: "Ulica 2", postal_code: "00000", min_net_saving_for_extra_store: "2.50" }),
    );
    render(<ShoppingSettingsForm initial={BASE} />);
    type("Ulica a číslo domu", "Ulica 2");
    type("PSČ (voliteľné)", "00000");
    type("Minimálna čistá úspora na ďalší obchod (€)", "2,50");
    submit();
    await screen.findByText("Uložené");
    expect(sentBody()).toEqual({
      street: "Ulica 2",
      postal_code: "00000",
      min_net_saving_for_extra_store: "2.50",
    });
    // po uložení sa upozornenie na neúplnú adresu stratí
    expect(screen.queryByText(/Adresa je zatiaľ neúplná/)).not.toBeInTheDocument();
  });

  it("ostatné polia: select, zoznamy, dosah, začiarkavacie polia", async () => {
    fetchMock.mockResolvedValue(json(BASE));
    render(<ShoppingSettingsForm initial={BASE} />);
    type("Spôsob nákupu", "pickup");
    type("Maximálny počet obchodov", "2");
    type("Dosah (km)", "7,5");
    type("Preferované obchody", "X, Y ,");
    type("Vylúčené obchody", "");
    fireEvent.click(screen.getByLabelText("Náklady na cestu"));
    fireEvent.click(screen.getByLabelText("Poplatok za doručenie"));
    submit();
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    expect(sentBody()).toEqual({
      purchase_mode: "pickup",
      max_stores: 2,
      search_radius_km: 7.5,
      preferred_stores: ["X", "Y"],
      excluded_stores: [],
      include_travel_cost: true,
      include_delivery_fee: false,
    });
  });

  it("klientská validácia: neplatná suma a dosah sa neodošlú", async () => {
    render(<ShoppingSettingsForm initial={BASE} />);
    type("Minimálna čistá úspora na ďalší obchod (€)", "2,555");
    type("Dosah (km)", "100");
    submit();
    expect(await screen.findByRole("alert")).toHaveTextContent("Skontrolujte zvýraznené polia.");
    expect(fetchMock).not.toHaveBeenCalled();
    const money = screen.getByLabelText("Minimálna čistá úspora na ďalší obchod (€)");
    expect(money).toHaveAttribute("aria-invalid", "true");
    expect(money).toHaveAccessibleDescription(/2 desatinné miesta/);
  });

  it("422 sa priradí k poliu (aj delivery_notes)", async () => {
    fetchMock.mockResolvedValue(
      json(
        {
          detail: [
            { loc: ["body", "delivery_notes"], msg: "bad", type: "x" },
            { loc: ["body", "city"], msg: "bad", type: "x" },
          ],
        },
        422,
      ),
    );
    render(<ShoppingSettingsForm initial={BASE} />);
    type("Inštrukcie k doručeniu", "text");
    type("Mesto", "Iné");
    submit();
    await waitFor(() =>
      expect(screen.getByLabelText("Inštrukcie k doručeniu")).toHaveAttribute("aria-invalid", "true"),
    );
    const notes = screen.getByLabelText("Inštrukcie k doručeniu");
    expect(notes).toHaveAccessibleDescription(/Hodnota nie je platná/);
    expect(screen.getByLabelText("Mesto")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByRole("alert")).toHaveTextContent("Skontrolujte zvýraznené polia.");
    expect(screen.queryByText("Uložené")).not.toBeInTheDocument();
    expect(screen.queryByText("bad")).not.toBeInTheDocument();
  });

  it("chyba siete -> alert po slovensky, hodnoty ostanú", async () => {
    fetchMock.mockRejectedValue(new TypeError("fail"));
    render(<ShoppingSettingsForm initial={BASE} />);
    type("Mesto", "Iné");
    submit();
    expect(await screen.findByRole("alert")).toHaveTextContent("Server nie je dostupný. Skúste to neskôr.");
    expect(screen.getByLabelText("Mesto")).toHaveValue("Iné");
  });

  it("počas ukladania je tlačidlo deaktivované", async () => {
    let resolve: (r: Response) => void = () => {};
    fetchMock.mockReturnValue(new Promise<Response>((r) => (resolve = r)));
    render(<ShoppingSettingsForm initial={BASE} />);
    type("Mesto", "Iné");
    submit();
    const button = await screen.findByRole("button", { name: /Ukladanie/ });
    expect(button).toBeDisabled();
    resolve(json({ ...BASE, city: "Iné" }));
    await screen.findByText("Uložené");
  });

  it("text s HTML sa zobrazí ako text", () => {
    const { container } = render(
      <ShoppingSettingsForm initial={{ ...BASE, delivery_notes: "<b>tučné</b>" }} />,
    );
    expect(screen.getByLabelText("Inštrukcie k doručeniu")).toHaveValue("<b>tučné</b>");
    expect(container.querySelector("b")).toBeNull();
  });

  it("zobrazí čas posledného uloženia v Europe/Bratislava", () => {
    render(<ShoppingSettingsForm initial={{ ...BASE, updated_at: "2026-01-15T11:30:00Z" }} />);
    expect(screen.getByText(/Naposledy uložené:/)).toHaveTextContent(/12:30/);
  });
});
