import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { AuthContext } from "./AuthProvider";
import type { AuthContextValue, LoginResult } from "./AuthProvider";
import { LoginPage } from "./LoginPage";

function setup(login: AuthContextValue["login"]) {
  const value: AuthContextValue = {
    status: "anonymous",
    user: null,
    login,
    logout: vi.fn(),
  };
  render(
    <AuthContext.Provider value={value}>
      <LoginPage />
    </AuthContext.Provider>,
  );
}

function fill(username: string, password: string) {
  fireEvent.change(screen.getByLabelText("Používateľské meno"), { target: { value: username } });
  fireEvent.change(screen.getByLabelText("Heslo"), { target: { value: password } });
}
const submitBtn = () => screen.getByRole("button", { name: "Prihlásiť sa" });

const secret = () => `pw-${Math.random().toString(36).slice(2)}`;

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
});

describe("LoginPage", () => {
  it("vykreslí nadpis, polia s labelmi a bez odkazov na registráciu", () => {
    setup(vi.fn());
    expect(screen.getByRole("heading", { name: "Prihlásenie" })).toBeInTheDocument();
    expect(screen.getByLabelText("Používateľské meno")).toHaveAttribute("autocomplete", "username");
    const pw = screen.getByLabelText("Heslo");
    expect(pw).toHaveAttribute("type", "password");
    expect(pw).toHaveAttribute("autocomplete", "current-password");
    expect(screen.getByRole("button", { name: "Prihlásiť sa" })).toBeEnabled();
    expect(screen.queryByRole("link")).toBeNull();
    expect(screen.queryByRole("alert")?.textContent).toBe("");
  });

  it("úspešný login: odošle údaje, odošle sa trim-nuté meno, storage ostáva prázdny", async () => {
    const login = vi.fn().mockResolvedValue({ ok: true } as LoginResult);
    setup(login);
    const pw = secret();
    fill("  u1 ", pw);
    fireEvent.submit(screen.getByRole("button", { name: "Prihlásiť sa" }).closest("form")!);
    await waitFor(() => expect(login).toHaveBeenCalledTimes(1));
    expect(login).toHaveBeenCalledWith({ username: "u1", password: pw });
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });

  it("401: zobrazí správu, vymaže heslo, fokus na heslo, aria atribúty", async () => {
    const msg = "Nesprávne používateľské meno alebo heslo.";
    setup(vi.fn().mockResolvedValue({ ok: false, message: msg }));
    fill("u1", secret());
    fireEvent.click(submitBtn());
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(msg);
    const pw = screen.getByLabelText("Heslo");
    expect(pw).toHaveValue("");
    expect(pw).toHaveFocus();
    expect(pw).toHaveAttribute("aria-invalid", "true");
    expect(pw).toHaveAttribute("aria-describedby", "login-error");
    expect(screen.getByLabelText("Používateľské meno")).toHaveValue("u1");
    expect(document.getElementById("login-error")).toBeInTheDocument();
  });

  it("429: zobrazí správu s časom", async () => {
    const msg = "Príliš veľa pokusov. Skúste to znova o 15 min.";
    setup(vi.fn().mockResolvedValue({ ok: false, message: msg }));
    fill("u1", secret());
    fireEvent.click(submitBtn());
    expect(await screen.findByRole("alert")).toHaveTextContent("o 15 min");
  });

  it("počas volania je tlačidlo deaktivované s textom Prihlasovanie…", async () => {
    let resolve!: (r: LoginResult) => void;
    const login = vi.fn().mockReturnValue(new Promise<LoginResult>((r) => (resolve = r)));
    setup(login);
    fill("u1", secret());
    fireEvent.click(submitBtn());
    const btn = await screen.findByRole("button", { name: "Prihlasovanie…" });
    expect(btn).toBeDisabled();
    resolve({ ok: true });
    await waitFor(() => expect(screen.getByRole("button", { name: "Prihlásiť sa" })).toBeEnabled());
  });
});
