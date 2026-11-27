import { BookOpen, CalendarDays, Heart, History, LayoutDashboard, Settings, ShoppingCart } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { StatusBadge } from "../components/StatusBadge";
import { useHealth } from "../hooks/useHealth";

const NAV_ITEMS: { label: string; Icon: LucideIcon }[] = [
  { label: "Prehľad", Icon: LayoutDashboard },
  { label: "Recepty", Icon: BookOpen },
  { label: "Nákup", Icon: ShoppingCart },
  { label: "Obľúbené", Icon: Heart },
  { label: "História", Icon: History },
  { label: "Nastavenia", Icon: Settings },
];

export function App() {
  const health = useHealth();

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
          {NAV_ITEMS.map(({ label, Icon }, index) => (
            <li key={label}>
              <button
                type="button"
                className="nav-item"
                aria-disabled="true"
                aria-current={index === 0 ? "page" : undefined}
                title="Zatiaľ nedostupné"
              >
                <Icon aria-hidden="true" size={20} />
                <span>{label}</span>
              </button>
            </li>
          ))}
        </ul>
      </nav>
      <div className="content">
        <header className="header">
          <h1>Meal Planner</h1>
        </header>
        <main id="hlavny-obsah" className="main" tabIndex={-1}>
          <section className="card" aria-labelledby="stav-nadpis">
            <h2 id="stav-nadpis">Stav aplikácie</h2>
            <p className="muted">Kostra projektu (Fáza 1). Funkcie plánovania zatiaľ nie sú dostupné.</p>
            <StatusBadge state={health} />
          </section>
        </main>
      </div>
    </div>
  );
}
