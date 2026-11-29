import { useEffect, useRef, useState } from "react";
import {
  BookOpen,
  CalendarDays,
  Heart,
  History,
  LayoutDashboard,
  LogOut,
  Settings,
  ShoppingCart,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { AuthProvider } from "../features/auth/AuthProvider";
import { LoginPage } from "../features/auth/LoginPage";
import { SettingsPage } from "../features/settings/SettingsPage";
import { useAuth } from "../hooks/useAuth";
import { useHealth } from "../hooks/useHealth";

type View = "overview" | "settings";

interface NavItem {
  label: string;
  Icon: LucideIcon;
  view?: View;
}

const NAV_ITEMS: NavItem[] = [
  { label: "Prehľad", Icon: LayoutDashboard, view: "overview" },
  { label: "Recepty", Icon: BookOpen },
  { label: "Nákup", Icon: ShoppingCart },
  { label: "Obľúbené", Icon: Heart },
  { label: "História", Icon: History },
  { label: "Nastavenia", Icon: Settings, view: "settings" },
];

function Overview() {
  const health = useHealth();
  return (
    <section className="card" aria-labelledby="stav-nadpis">
      <h1 id="stav-nadpis">Prehľad</h1>
      <h2>Stav aplikácie</h2>
      <p className="muted">Kostra projektu. Funkcie plánovania zatiaľ nie sú dostupné.</p>
      <StatusBadge state={health} />
    </section>
  );
}

function AuthenticatedLayout() {
  const { user, logout } = useAuth();
  const [view, setView] = useState<View>("overview");
  const mainRef = useRef<HTMLElement>(null);
  const firstRender = useRef(true);

  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    mainRef.current?.focus();
  }, [view]);

  return (
    <div className="app">
      <a className="skip-link" href="#hlavny-obsah">
        Preskočiť na obsah
      </a>
      <nav className="sidebar" aria-label="Hlavná navigácia">
        <div className="sidebar__logo">
          <CalendarDays aria-hidden="true" size={22} />
          <span>Meal Planner</span>
        </div>
        <ul className="sidebar__list">
          {NAV_ITEMS.map(({ label, Icon, view: target }) => {
            const enabled = target !== undefined;
            return (
              <li key={label}>
                <button
                  type="button"
                  className={enabled ? "nav-item nav-item--enabled" : "nav-item"}
                  aria-disabled={enabled ? undefined : "true"}
                  aria-current={target === view ? "page" : undefined}
                  title={enabled ? undefined : "Zatiaľ nedostupné"}
                  onClick={enabled ? () => setView(target) : undefined}
                >
                  <Icon aria-hidden="true" size={20} />
                  <span>{label}</span>
                </button>
              </li>
            );
          })}
        </ul>
      </nav>
      <div className="content">
        <header className="header">
          <p className="header__title">Meal Planner</p>
          <div className="header__user">
            <span>Prihlásený: {user?.display_name}</span>
            <button type="button" className="header__logout" onClick={() => void logout()}>
              <LogOut aria-hidden="true" size={18} />
              <span>Odhlásiť sa</span>
            </button>
          </div>
        </header>
        <main id="hlavny-obsah" className="main" tabIndex={-1} ref={mainRef}>
          {view === "overview" ? <Overview /> : <SettingsPage />}
        </main>
      </div>
    </div>
  );
}

function Root() {
  const { status } = useAuth();
  if (status === "loading") {
    return (
      <main className="main">
        <p role="status">Načítavanie…</p>
      </main>
    );
  }
  if (status === "anonymous") return <LoginPage />;
  return <AuthenticatedLayout />;
}

export function App() {
  return (
    <AuthProvider>
      <Root />
    </AuthProvider>
  );
}
