import { CheckCircle2, Loader2, XCircle } from "lucide-react";
import type { HealthState } from "../hooks/useHealth";

const LABELS: Record<HealthState["kind"], string> = {
  loading: "Kontrolujem stav backendu…",
  ok: "Backend funguje",
  error: "Backend nie je dostupný",
};

export function StatusBadge({ state }: { state: HealthState }) {
  const Icon =
    state.kind === "ok" ? CheckCircle2 : state.kind === "error" ? XCircle : Loader2;
  return (
    <p className={`status-badge status-badge--${state.kind}`} role="status">
      <Icon aria-hidden="true" size={18} />
      <span>{LABELS[state.kind]}</span>
    </p>
  );
}
