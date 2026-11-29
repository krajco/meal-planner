import { useCallback, useEffect, useState } from "react";
import { AlertCircle, Loader2 } from "lucide-react";
import { getProfile, getShoppingSettings } from "../../services/profileApi";
import type { Profile, ShoppingSettings } from "../../types/profile";
import { ProfileForm } from "./ProfileForm";
import { ShoppingSettingsForm } from "./ShoppingSettingsForm";
import "./settings.css";

type LoadState =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "ready"; profile: Profile; shopping: ShoppingSettings };

/**
 * Chyby 401 rieši globálny poslucháč v AuthProvider (prepne na "anonymous"),
 * preto tu useAuth netreba.
 */
export function SettingsPage() {
  const [state, setState] = useState<LoadState>({ kind: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([getProfile(controller.signal), getShoppingSettings(controller.signal)])
      .then(([profile, shopping]) => {
        if (controller.signal.aborted) return;
        setState({ kind: "ready", profile, shopping });
      })
      .catch(() => {
        if (controller.signal.aborted) return;
        setState({
          kind: "error",
          message: "Nastavenia sa nepodarilo načítať. Skúste to znova.",
        });
      });
    return () => controller.abort();
  }, [attempt]);

  const retry = useCallback(() => {
    setState({ kind: "loading" });
    setAttempt((n) => n + 1);
  }, []);

  return (
    <section className="settings-page" aria-labelledby="settings-heading">
      <h1 id="settings-heading">Nastavenia</h1>
      {state.kind === "loading" && (
        <p role="status" className="settings-meta">
          <Loader2 size={18} aria-hidden="true" className="settings-spin" /> Načítavanie…
        </p>
      )}
      {state.kind === "error" && (
        <div role="alert" className="settings-error">
          <p>
            <AlertCircle size={18} aria-hidden="true" /> <span>{state.message}</span>
          </p>
          <button type="button" onClick={retry}>
            Skúsiť znova
          </button>
        </div>
      )}
      {state.kind === "ready" && (
        <>
          <ProfileForm initial={state.profile} />
          <ShoppingSettingsForm initial={state.shopping} />
        </>
      )}
    </section>
  );
}
