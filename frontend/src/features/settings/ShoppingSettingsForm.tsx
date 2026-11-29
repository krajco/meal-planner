import { useEffect, useId, useRef, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { AlertCircle, CheckCircle2, Info, Loader2 } from "lucide-react";
import { ApiError } from "../../services/http";
import { updateShoppingSettings } from "../../services/profileApi";
import type {
  PurchaseMode,
  ShoppingSettings,
  ShoppingSettingsUpdate,
} from "../../types/profile";
import "./settings.css";

export const DELIVERY_NOTES_MAX = 500;

/* ---------- čisté pomocné funkcie (bez Reactu) ---------- */

export interface FormValues {
  street: string;
  city: string;
  district: string;
  postal_code: string;
  country_code: string;
  delivery_notes: string;
  purchase_mode: PurchaseMode;
  search_radius_km: string;
  preferred_stores: string;
  excluded_stores: string;
  max_stores: string;
  min_net_saving_for_extra_store: string;
  include_delivery_fee: boolean;
  include_minimum_order_cost: boolean;
  include_travel_cost: boolean;
}

export type FieldErrors = Partial<Record<string, string>>;

/** Suma ako reťazec: čiarka -> bodka, max. 2 desatinné miesta, doplnenie na 2 miesta. Bez float. */
export function normalizeMoney(raw: string): string | null {
  const value = raw.trim().replace(",", ".");
  const match = /^(\d+)(?:\.(\d{1,2}))?$/.exec(value);
  if (!match) return null;
  const integer = match[1].replace(/^0+(?=\d)/, "");
  const fraction = (match[2] ?? "").padEnd(2, "0");
  return `${integer}.${fraction}`;
}

export function parseStores(raw: string): string[] {
  return raw
    .split(",")
    .map((part) => part.trim())
    .filter((part) => part.length > 0);
}

function parseRadius(raw: string): number | null {
  const value = raw.trim().replace(",", ".");
  if (!/^\d+(\.\d+)?$/.test(value)) return null;
  return Number(value);
}

export function toFormValues(s: ShoppingSettings): FormValues {
  return {
    street: s.street,
    city: s.city,
    district: s.district,
    postal_code: s.postal_code ?? "",
    country_code: s.country_code,
    delivery_notes: s.delivery_notes ?? "",
    purchase_mode: s.purchase_mode,
    search_radius_km: String(s.search_radius_km),
    preferred_stores: s.preferred_stores.join(", "),
    excluded_stores: s.excluded_stores.join(", "),
    max_stores: String(s.max_stores),
    min_net_saving_for_extra_store:
      normalizeMoney(s.min_net_saving_for_extra_store) ?? s.min_net_saving_for_extra_store,
    include_delivery_fee: s.include_delivery_fee,
    include_minimum_order_cost: s.include_minimum_order_cost,
    include_travel_cost: s.include_travel_cost,
  };
}

function sameList(a: string[], b: string[]): boolean {
  return a.length === b.length && a.every((item, i) => item === b[i]);
}

export function validate(values: FormValues): FieldErrors {
  const errors: FieldErrors = {};
  for (const key of ["street", "city", "district"] as const) {
    if (values[key].trim().length > 128) errors[key] = "Najviac 128 znakov.";
  }
  if (values.postal_code.trim().length > 16) errors.postal_code = "Najviac 16 znakov.";
  if (!/^[A-Za-z]{2}$/.test(values.country_code.trim())) {
    errors.country_code = "Zadajte dvojpísmenový kód krajiny.";
  }
  if (values.delivery_notes.trim().length > DELIVERY_NOTES_MAX) {
    errors.delivery_notes = `Najviac ${DELIVERY_NOTES_MAX} znakov.`;
  }
  const radius = parseRadius(values.search_radius_km);
  if (radius === null || radius < 0.5 || radius > 50) {
    errors.search_radius_km = "Zadajte číslo od 0,5 do 50.";
  }
  if (normalizeMoney(values.min_net_saving_for_extra_store) === null) {
    errors.min_net_saving_for_extra_store =
      "Zadajte sumu v eurách, najviac na 2 desatinné miesta.";
  }
  return errors;
}

/** Vráti iba zmenené polia (PATCH). Predpokladá, že `validate` nenašiel chybu. */
export function buildUpdate(initial: ShoppingSettings, values: FormValues): ShoppingSettingsUpdate {
  const base = toFormValues(initial);
  const update: ShoppingSettingsUpdate = {};

  for (const key of ["street", "city", "district"] as const) {
    if (values[key].trim() !== base[key].trim()) update[key] = values[key].trim();
  }
  if (values.postal_code.trim() !== base.postal_code.trim()) {
    update.postal_code = values.postal_code.trim() === "" ? null : values.postal_code.trim();
  }
  if (values.country_code.trim().toUpperCase() !== base.country_code) {
    update.country_code = values.country_code.trim().toUpperCase();
  }
  if (values.delivery_notes.trim() !== base.delivery_notes.trim()) {
    update.delivery_notes =
      values.delivery_notes.trim() === "" ? null : values.delivery_notes.trim();
  }
  if (values.purchase_mode !== base.purchase_mode) update.purchase_mode = values.purchase_mode;

  const radius = parseRadius(values.search_radius_km);
  if (radius !== null && radius !== initial.search_radius_km) update.search_radius_km = radius;

  const preferred = parseStores(values.preferred_stores);
  if (!sameList(preferred, initial.preferred_stores)) update.preferred_stores = preferred;
  const excluded = parseStores(values.excluded_stores);
  if (!sameList(excluded, initial.excluded_stores)) update.excluded_stores = excluded;

  const maxStores = Number(values.max_stores);
  if (maxStores !== initial.max_stores) update.max_stores = maxStores;

  const money = normalizeMoney(values.min_net_saving_for_extra_store);
  if (money !== null && money !== base.min_net_saving_for_extra_store) {
    update.min_net_saving_for_extra_store = money;
  }
  for (const key of [
    "include_delivery_fee",
    "include_minimum_order_cost",
    "include_travel_cost",
  ] as const) {
    if (values[key] !== base[key]) update[key] = values[key];
  }
  return update;
}

export function isAddressIncomplete(s: ShoppingSettings): boolean {
  return (
    s.street.trim() === "" ||
    !/\d/.test(s.street) ||
    s.city.trim() === "" ||
    s.district.trim() === "" ||
    (s.postal_code ?? "").trim() === ""
  );
}

/** Mapuje chybu API na správy pri poliach a celkovú správu (slovensky). */
export function mapSaveError(error: unknown): { fields: FieldErrors; general: string } {
  if (error instanceof ApiError) {
    if (error.status === 0) {
      return { fields: {}, general: "Server nie je dostupný. Skúste to neskôr." };
    }
    if (error.status === 422) {
      const fields: FieldErrors = {};
      for (const name of Object.keys(error.fieldErrors ?? {})) {
        fields[name] = "Hodnota nie je platná. Skontrolujte ju a skúste to znova.";
      }
      return { fields, general: "Skontrolujte zvýraznené polia." };
    }
    if (error.status === 403) {
      return { fields: {}, general: "Uloženie nebolo povolené." };
    }
  }
  return { fields: {}, general: "Uloženie zlyhalo. Skúste to znova." };
}

const ORDER = [
  "street",
  "city",
  "district",
  "postal_code",
  "country_code",
  "delivery_notes",
  "purchase_mode",
  "search_radius_km",
  "preferred_stores",
  "excluded_stores",
  "max_stores",
  "min_net_saving_for_extra_store",
];

/* ---------- komponenty ---------- */

interface FieldProps {
  id: string;
  label: string;
  hint?: string;
  error?: string;
  children: (aria: { id: string; "aria-invalid": boolean; "aria-describedby"?: string }) => ReactNode;
}

function Field({ id, label, hint, error, children }: FieldProps) {
  const hintId = `${id}-hint`;
  const errorId = `${id}-error`;
  const describedBy = [hint ? hintId : "", error ? errorId : ""].filter(Boolean).join(" ");
  return (
    <div className="settings-field">
      <label htmlFor={id}>{label}</label>
      {children({
        id,
        "aria-invalid": Boolean(error),
        "aria-describedby": describedBy || undefined,
      })}
      {hint && (
        <p id={hintId} className="settings-hint">
          {hint}
        </p>
      )}
      {error && (
        <p id={errorId} className="settings-field-error">
          <AlertCircle size={16} aria-hidden="true" /> <span>{error}</span>
        </p>
      )}
    </div>
  );
}

export function formatUpdatedAt(value: string | null): string | null {
  if (!value) return null;
  const hasZone = /(Z|[+-]\d{2}:?\d{2})$/.test(value);
  const date = new Date(hasZone ? value : `${value}Z`);
  if (Number.isNaN(date.getTime())) return null;
  return new Intl.DateTimeFormat("sk-SK", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Europe/Bratislava",
  }).format(date);
}

interface Props {
  initial: ShoppingSettings;
  onSaved?: (saved: ShoppingSettings) => void;
}

export function ShoppingSettingsForm({ initial, onSaved }: Props) {
  const uid = useId();
  const fid = (name: string) => `${uid}-${name}`;
  const [saved, setSaved] = useState<ShoppingSettings>(initial);
  const [values, setValues] = useState<FormValues>(() => toFormValues(initial));
  const [errors, setErrors] = useState<FieldErrors>({});
  const [general, setGeneral] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const mounted = useRef(true);
  const focusAfter = useRef<string | null>(null);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  useEffect(() => {
    if (focusAfter.current && Object.keys(errors).length > 0) {
      document.getElementById(fid(focusAfter.current))?.focus();
    }
    focusAfter.current = null;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [errors]);

  function set<K extends keyof FormValues>(key: K, value: FormValues[K]) {
    setValues((prev) => ({ ...prev, [key]: value }));
    setSuccess(null);
    if (errors[key]) setErrors((prev) => ({ ...prev, [key]: undefined }));
  }

  function showErrors(fields: FieldErrors, message: string) {
    const first = ORDER.find((name) => fields[name]);
    focusAfter.current = first ?? null;
    setErrors(fields);
    setGeneral(message);
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (saving) return;
    setSuccess(null);
    setGeneral(null);

    const clientErrors = validate(values);
    if (Object.keys(clientErrors).length > 0) {
      showErrors(clientErrors, "Skontrolujte zvýraznené polia.");
      return;
    }
    setErrors({});
    const update = buildUpdate(saved, values);
    if (Object.keys(update).length === 0) {
      setSuccess("Žiadne zmeny na uloženie.");
      return;
    }
    setSaving(true);
    try {
      const result = await updateShoppingSettings(update);
      if (!mounted.current) return;
      setSaved(result);
      setValues(toFormValues(result));
      setSuccess("Uložené");
      onSaved?.(result);
    } catch (error) {
      if (!mounted.current) return;
      const mapped = mapSaveError(error);
      showErrors(mapped.fields, mapped.general);
    } finally {
      if (mounted.current) setSaving(false);
    }
  }

  const updatedAt = formatUpdatedAt(saved.updated_at);
  const notesLength = values.delivery_notes.length;

  return (
    <form className="settings-form" onSubmit={handleSubmit} noValidate aria-labelledby={fid("title")}>
      <h2 id={fid("title")}>Nákupná adresa a nastavenia</h2>

      {isAddressIncomplete(saved) && (
        <p className="settings-info">
          <Info size={18} aria-hidden="true" />{" "}
          <span>
            Adresa je zatiaľ neúplná. Doplňte číslo domu a PSČ. Súradnice sa nezisťujú; dostupnosť
            doručenia sa overí samostatne.
          </span>
        </p>
      )}

      <fieldset>
        <legend>Adresa</legend>
        <Field
          id={fid("street")}
          label="Ulica a číslo domu"
          hint="Číslo domu zadajte spolu s ulicou."
          error={errors.street}
        >
          {(aria) => (
            <input
              {...aria}
              type="text"
              autoComplete="off"
              value={values.street}
              onChange={(e) => set("street", e.target.value)}
            />
          )}
        </Field>
        <Field id={fid("city")} label="Mesto" error={errors.city}>
          {(aria) => (
            <input
              {...aria}
              type="text"
              autoComplete="off"
              value={values.city}
              onChange={(e) => set("city", e.target.value)}
            />
          )}
        </Field>
        <Field id={fid("district")} label="Mestská časť" error={errors.district}>
          {(aria) => (
            <input
              {...aria}
              type="text"
              autoComplete="off"
              value={values.district}
              onChange={(e) => set("district", e.target.value)}
            />
          )}
        </Field>
        <Field id={fid("postal_code")} label="PSČ (voliteľné)" error={errors.postal_code}>
          {(aria) => (
            <input
              {...aria}
              type="text"
              autoComplete="off"
              value={values.postal_code}
              onChange={(e) => set("postal_code", e.target.value)}
            />
          )}
        </Field>
        <Field
          id={fid("country_code")}
          label="Krajina (kód)"
          hint="Dvojpísmenový kód, napríklad SK."
          error={errors.country_code}
        >
          {(aria) => (
            <input
              {...aria}
              type="text"
              maxLength={2}
              autoComplete="off"
              value={values.country_code}
              onChange={(e) => set("country_code", e.target.value)}
            />
          )}
        </Field>
        <Field
          id={fid("delivery_notes")}
          label="Inštrukcie k doručeniu"
          hint="Voliteľné, napríklad poschodie alebo kód od brány. Najviac 500 znakov."
          error={errors.delivery_notes}
        >
          {(aria) => (
            <>
              <textarea
                {...aria}
                rows={3}
                maxLength={DELIVERY_NOTES_MAX}
                autoComplete="off"
                value={values.delivery_notes}
                onChange={(e) => set("delivery_notes", e.target.value)}
              />
              <p className="settings-counter" aria-live="polite">
                {notesLength} / {DELIVERY_NOTES_MAX}
              </p>
            </>
          )}
        </Field>
      </fieldset>

      <fieldset>
        <legend>Nákup</legend>
        <Field id={fid("purchase_mode")} label="Spôsob nákupu" error={errors.purchase_mode}>
          {(aria) => (
            <select
              {...aria}
              value={values.purchase_mode}
              onChange={(e) => set("purchase_mode", e.target.value as PurchaseMode)}
            >
              <option value="delivery">Doručenie</option>
              <option value="pickup">Osobný odber</option>
              <option value="both">Oboje</option>
            </select>
          )}
        </Field>
        <Field id={fid("search_radius_km")} label="Dosah (km)" error={errors.search_radius_km}>
          {(aria) => (
            <input
              {...aria}
              type="text"
              inputMode="decimal"
              autoComplete="off"
              value={values.search_radius_km}
              onChange={(e) => set("search_radius_km", e.target.value)}
            />
          )}
        </Field>
        <Field
          id={fid("preferred_stores")}
          label="Preferované obchody"
          hint="Názvy oddelené čiarkou."
          error={errors.preferred_stores}
        >
          {(aria) => (
            <input
              {...aria}
              type="text"
              autoComplete="off"
              value={values.preferred_stores}
              onChange={(e) => set("preferred_stores", e.target.value)}
            />
          )}
        </Field>
        <Field
          id={fid("excluded_stores")}
          label="Vylúčené obchody"
          hint="Názvy oddelené čiarkou."
          error={errors.excluded_stores}
        >
          {(aria) => (
            <input
              {...aria}
              type="text"
              autoComplete="off"
              value={values.excluded_stores}
              onChange={(e) => set("excluded_stores", e.target.value)}
            />
          )}
        </Field>
        <Field id={fid("max_stores")} label="Maximálny počet obchodov" error={errors.max_stores}>
          {(aria) => (
            <select
              {...aria}
              value={values.max_stores}
              onChange={(e) => set("max_stores", e.target.value)}
            >
              <option value="1">1</option>
              <option value="2">2</option>
              <option value="3">3</option>
            </select>
          )}
        </Field>
        <Field
          id={fid("min_net_saving_for_extra_store")}
          label="Minimálna čistá úspora na ďalší obchod (€)"
          hint="Môžete použiť čiarku alebo bodku."
          error={errors.min_net_saving_for_extra_store}
        >
          {(aria) => (
            <input
              {...aria}
              type="text"
              inputMode="decimal"
              autoComplete="off"
              value={values.min_net_saving_for_extra_store}
              onChange={(e) => set("min_net_saving_for_extra_store", e.target.value)}
            />
          )}
        </Field>
      </fieldset>

      <fieldset>
        <legend>Do ceny započítať</legend>
        <label className="settings-check">
          <input
            type="checkbox"
            checked={values.include_delivery_fee}
            onChange={(e) => set("include_delivery_fee", e.target.checked)}
          />
          <span>Poplatok za doručenie</span>
        </label>
        <label className="settings-check">
          <input
            type="checkbox"
            checked={values.include_minimum_order_cost}
            onChange={(e) => set("include_minimum_order_cost", e.target.checked)}
          />
          <span>Minimálnu objednávku</span>
        </label>
        <label className="settings-check">
          <input
            type="checkbox"
            checked={values.include_travel_cost}
            onChange={(e) => set("include_travel_cost", e.target.checked)}
          />
          <span>Náklady na cestu</span>
        </label>
      </fieldset>

      <div className="settings-actions">
        <button type="submit" disabled={saving}>
          {saving ? (
            <>
              <Loader2 size={18} aria-hidden="true" className="settings-spin" /> Ukladanie…
            </>
          ) : (
            "Uložiť"
          )}
        </button>
        {updatedAt && <p className="settings-meta">Naposledy uložené: {updatedAt}</p>}
      </div>

      <div role="status" className="settings-message-slot">
        {success && (
          <p className="settings-success">
            <CheckCircle2 size={18} aria-hidden="true" /> <span>{success}</span>
          </p>
        )}
      </div>
      <div role="alert" className="settings-message-slot">
        {general && (
          <p className="settings-error">
            <AlertCircle size={18} aria-hidden="true" /> <span>{general}</span>
          </p>
        )}
      </div>
    </form>
  );
}
