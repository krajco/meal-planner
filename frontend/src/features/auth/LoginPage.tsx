import { useRef, useState } from "react";
import type { FormEvent } from "react";
import { useAuth } from "../../hooks/useAuth";
import "./LoginPage.css";

export function LoginPage() {
  const { login } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const passwordRef = useRef<HTMLInputElement>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;
    setSubmitting(true);
    setError(null);
    const result = await login({ username: username.trim(), password });
    setSubmitting(false);
    setPassword("");
    if (!result.ok) {
      setError(result.message);
      passwordRef.current?.focus();
    }
  }

  const describedBy = error ? "login-error" : undefined;

  return (
    <main className="login-page">
      <form className="login-card" onSubmit={handleSubmit} aria-labelledby="login-title">
        <h1 id="login-title" className="login-title">
          Prihlásenie
        </h1>

        <div className="login-error-area" role="alert">
          {error && (
            <p id="login-error" className="login-error">
              <span aria-hidden="true" className="login-error-icon">
                ⚠
              </span>
              <span>{error}</span>
            </p>
          )}
        </div>

        <div className="login-field">
          <label htmlFor="login-username">Používateľské meno</label>
          <input
            id="login-username"
            name="username"
            type="text"
            autoComplete="username"
            autoCapitalize="none"
            spellCheck={false}
            required
            maxLength={64}
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            aria-invalid={error ? true : undefined}
            aria-describedby={describedBy}
          />
        </div>

        <div className="login-field">
          <label htmlFor="login-password">Heslo</label>
          <input
            id="login-password"
            name="password"
            type="password"
            autoComplete="current-password"
            required
            maxLength={128}
            ref={passwordRef}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            aria-invalid={error ? true : undefined}
            aria-describedby={describedBy}
          />
        </div>

        <button type="submit" className="login-submit" disabled={submitting}>
          {submitting ? "Prihlasovanie…" : "Prihlásiť sa"}
        </button>
      </form>
    </main>
  );
}
