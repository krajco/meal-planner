import { useEffect, useId, useRef, useState } from "react";
import type { FormEvent } from "react";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";
import { ApiError } from "../../services/http";
import { updateProfile } from "../../services/profileApi";
import type { Profile } from "../../types/profile";
import "./settings.css";

interface Props {
  initial: Profile;
  onSaved?: (saved: Profile) => void;
}

/** Avatar sa vo Fáze 2 v UI needituje. */
export function ProfileForm({ initial, onSaved }: Props) {
  const uid = useId();
  const nameId = `${uid}-display-name`;
  const [saved, setSaved] = useState<Profile>(initial);
  const [name, setName] = useState(initial.display_name);
  const [fieldError, setFieldError] = useState<string | null>(null);
  const [general, setGeneral] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const mounted = useRef(true);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  function fail(field: string | null, general: string) {
    setFieldError(field);
    setGeneral(general);
    if (field) inputRef.current?.focus();
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (saving) return;
    setSuccess(null);
    setGeneral(null);
    setFieldError(null);

    const trimmed = name.trim();
    if (trimmed.length < 1 || trimmed.length > 128) {
      fail("Zadajte meno dlhé 1 až 128 znakov.", "Skontrolujte zvýraznené polia.");
      return;
    }
    if (trimmed === saved.display_name) {
      setSuccess("Žiadne zmeny na uloženie.");
      return;
    }
    setSaving(true);
    try {
      const result = await updateProfile({ display_name: trimmed });
      if (!mounted.current) return;
      setSaved(result);
      setName(result.display_name);
      setSuccess("Uložené");
      onSaved?.(result);
    } catch (error) {
      if (!mounted.current) return;
      if (error instanceof ApiError && error.status === 422) {
        fail("Hodnota nie je platná. Skontrolujte ju a skúste to znova.", "Skontrolujte zvýraznené polia.");
      } else if (error instanceof ApiError && error.status === 0) {
        fail(null, "Server nie je dostupný. Skúste to neskôr.");
      } else if (error instanceof ApiError && error.status === 403) {
        fail(null, "Uloženie nebolo povolené.");
      } else {
        fail(null, "Uloženie zlyhalo. Skúste to znova.");
      }
    } finally {
      if (mounted.current) setSaving(false);
    }
  }

  return (
    <form className="settings-form" onSubmit={handleSubmit} noValidate aria-labelledby={`${uid}-title`}>
      <h2 id={`${uid}-title`}>Profil</h2>
      <fieldset>
        <legend>Osobné údaje</legend>
        <div className="settings-field">
          <label htmlFor={nameId}>Zobrazované meno</label>
          <input
            ref={inputRef}
            id={nameId}
            type="text"
            autoComplete="nickname"
            value={name}
            aria-invalid={Boolean(fieldError)}
            aria-describedby={fieldError ? `${nameId}-error` : undefined}
            onChange={(e) => {
              setName(e.target.value);
              setSuccess(null);
              setFieldError(null);
            }}
          />
          {fieldError && (
            <p id={`${nameId}-error`} className="settings-field-error">
              <AlertCircle size={16} aria-hidden="true" /> <span>{fieldError}</span>
            </p>
          )}
        </div>
      </fieldset>
      <div className="settings-actions">
        <button type="submit" disabled={saving}>
          {saving ? (
            <>
              <Loader2 size={18} aria-hidden="true" className="settings-spin" /> Ukladanie…
            </>
          ) : (
            "Uložiť profil"
          )}
        </button>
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
