import { useState } from "react";
import {
  Bug,
  Eye,
  EyeOff,
  Leaf,
  LockKeyhole,
  Mail,
  UserRound,
} from "lucide-react";

const API = import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, "") || "/api";

export default function AccountGate({ onSignedIn }) {
  const [mode, setMode] = useState(
    new URLSearchParams(location.search).has("reset") ? "reset" : "login",
  );
  const [form, setForm] = useState({
    username: "",
    email: "",
    password: "",
    confirm: "",
    token: new URLSearchParams(location.search).get("reset") || "",
  });
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const update = (key) => (event) =>
    setForm((value) => ({ ...value, [key]: event.target.value }));

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      let endpoint, payload;
      if (mode === "forgot") {
        endpoint = "forgot-password";
        payload = { email: form.email };
      } else if (mode === "reset") {
        if (form.password !== form.confirm) {
          throw new Error("Passwords do not match.");
        }
        endpoint = "reset-password";
        payload = { token: form.token, password: form.password };
      } else if (mode === "register") {
        if (form.password !== form.confirm) {
          throw new Error("Passwords do not match.");
        }
        endpoint = "register";
        payload = {
          username: form.username,
          email: form.email,
          password: form.password,
        };
      } else {
        endpoint = "login";
        payload = { username: form.username, password: form.password };
      }
      const response = await fetch(`${API}/auth/${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Unable to complete request.");
      }
      if (data.token) {
        onSignedIn(data);
        return;
      }
      setNotice(data.message);
      if (mode === "reset") {
        history.replaceState({}, "", location.pathname);
        setMode("login");
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const title = mode === "register"
    ? "Create your account"
    : mode === "forgot"
    ? "Reset your password"
    : mode === "reset"
    ? "Choose a new password"
    : "Welcome back";
  const fieldClass =
    "w-full rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-emerald-500 focus:ring-4 focus:ring-emerald-500/10";
  return (
    <main className="auth-shell min-h-screen">
      <section className="auth-story">
        <a className="brand-lockup" href="#">
          <span className="brand-mark">
            <Bug size={21} />
          </span>{" "}
          Green Vision AI
        </a>
        <div className="story-copy">
          <span className="eyebrow">
            <Leaf size={14} /> FIELD INTELLIGENCE
          </span>
          <h1>
            Healthier crops<br />start with <em>clarity.</em>
          </h1>
          <p>
            Turn field photos into useful pest insights. Green Vision AI brings
            detection, lighting awareness, and a practical workflow into one
            place.
          </p>
          <div className="story-metrics">
            <div>
              <strong>01</strong>
              <span>Upload a field image</span>
            </div>
            <div>
              <strong>02</strong>
              <span>Review detections</span>
            </div>
            <div>
              <strong>03</strong>
              <span>Make informed decisions</span>
            </div>
          </div>
        </div>
        <span className="story-foot">ILLUMINATION-ROBUST CROP MONITORING</span>
      </section>
      <section className="auth-panel">
        <div className="auth-card">
          <span className="eyebrow">GREEN VISION AI WORKSPACE</span>
          <h2>{title}</h2>
          <p className="auth-subtitle">
            {mode === "login"
              ? "Sign in to continue to your field workspace."
              : mode === "register"
              ? "Set up your account to start exploring Green Vision AI."
              : mode === "forgot"
              ? "Enter your account email and we’ll send a secure reset link."
              : "Your reset link is ready. Choose a strong password."}
          </p>
          <form onSubmit={submit} className="auth-form">
            {(mode === "login" || mode === "register") && (
              <label>
                Username<span className="input-wrap">
                  <UserRound size={17} />
                  <input
                    className={fieldClass}
                    autoComplete="username"
                    minLength={3}
                    required
                    value={form.username}
                    onChange={update("username")}
                    placeholder="Your username"
                  />
                </span>
              </label>
            )}
            {(mode === "register" || mode === "forgot") && (
              <label>
                Email address<span className="input-wrap">
                  <Mail size={17} />
                  <input
                    className={fieldClass}
                    type="email"
                    autoComplete="email"
                    required
                    value={form.email}
                    onChange={update("email")}
                    placeholder="you@example.com"
                  />
                </span>
              </label>
            )}
            {mode === "reset" && (
              <label>
                Reset token<input
                  className={fieldClass}
                  required
                  value={form.token}
                  onChange={update("token")}
                  placeholder="Paste the reset token"
                />
              </label>
            )}
            {(mode === "login" || mode === "register" || mode === "reset") && (
              <label>
                Password<span className="input-wrap">
                  <LockKeyhole size={17} />
                  <input
                    className={fieldClass}
                    type={showPassword ? "text" : "password"}
                    autoComplete={mode === "login"
                      ? "current-password"
                      : "new-password"}
                    minLength={8}
                    required
                    value={form.password}
                    onChange={update("password")}
                    placeholder={mode === "login"
                      ? "Enter your password"
                      : "At least 8 characters"}
                  />
                  <button
                    type="button"
                    className="password-eye"
                    onClick={() => setShowPassword((v) => !v)}
                    aria-label={showPassword
                      ? "Hide password"
                      : "Show password"}
                  >
                    {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                  </button>
                </span>
              </label>
            )}
            {(mode === "register" || mode === "reset") && (
              <label>
                Confirm password<span className="input-wrap">
                  <LockKeyhole size={17} />
                  <input
                    className={fieldClass}
                    type={showConfirm ? "text" : "password"}
                    autoComplete="new-password"
                    minLength={8}
                    required
                    value={form.confirm}
                    onChange={update("confirm")}
                    placeholder="Enter it again"
                    aria-invalid={Boolean(form.confirm && form.password !== form.confirm)}
                  />
                  <button
                    type="button"
                    className="password-eye"
                    onClick={() => setShowConfirm((visible) => !visible)}
                    aria-label={showConfirm ? "Hide confirm password" : "Show confirm password"}
                  >
                    {showConfirm ? <EyeOff size={17} /> : <Eye size={17} />}
                  </button>
                </span>
                {form.confirm && form.password !== form.confirm && (
                  <span className="password-mismatch" role="alert">Passwords do not match yet.</span>
                )}
                {form.confirm && form.password === form.confirm && (
                  <span className="password-match" role="status">Passwords match.</span>
                )}
              </label>
            )}
            {mode === "login" && (
              <button
                type="button"
                className="text-action forgot-action"
                onClick={() => setMode("forgot")}
              >
                Forgot password?
              </button>
            )}
            {error && (
              <p className="form-message form-error" role="alert">{error}</p>
            )}
            {notice && (
              <p className="form-message form-success" role="status">
                {notice}
              </p>
            )}
            <button className="auth-submit" disabled={busy}>
              {busy
                ? "Please wait…"
                : mode === "login"
                ? "Sign in"
                : mode === "register"
                ? "Create account"
                : mode === "forgot"
                ? "Send reset link"
                : "Update password"}
            </button>
          </form>
          <div className="auth-switch">
            {mode === "login"
              ? (
                <>
                  New to Green Vision AI?{" "}
                  <button
                    className="text-action"
                    onClick={() => setMode("register")}
                  >
                    Create an account
                  </button>
                </>
              )
              : (
                <>
                  Already have an account?{" "}
                  <button
                    className="text-action"
                    onClick={() => setMode("login")}
                  >
                    Sign in
                  </button>
                </>
              )}
          </div>
          <div className="auth-security">
            <LockKeyhole size={14} /> Your account details are stored securely.
          </div>
        </div>
        <span className="auth-copyright">
          © 2026 Green Vision AI · Built for better field decisions
        </span>
      </section>
    </main>
  );
}
