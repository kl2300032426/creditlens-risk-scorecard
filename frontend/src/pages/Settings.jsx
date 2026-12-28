import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { apiJson, clearSession, getUser, saveSession } from "../api";
import AppShell from "../components/AppShell";
import Icon from "../components/Icon";
import { Alert, PageHead, Spinner } from "../components/ui";
import { useTheme } from "../lib/theme";

function Settings() {
  const navigate = useNavigate();
  const user = getUser() || {};
  const [theme, setTheme] = useTheme();
  const [form, setForm] = useState({ current_password: "", new_password: "", confirm: "" });
  const [state, setState] = useState({ busy: false, ok: "", error: "" });

  const set = (e) => setForm((f) => ({ ...f, [e.target.name]: e.target.value }));
  const submit = async (e) => {
    e.preventDefault();
    if (form.new_password !== form.confirm) {
      setState({ busy: false, ok: "", error: "The new passwords do not match." });
      return;
    }
    setState({ busy: true, ok: "", error: "" });
    try {
      const data = await apiJson("/api/auth/password", {
        method: "POST", body: JSON.stringify({ current_password: form.current_password, new_password: form.new_password }),
      });
      if (data.token) {
        saveSession({ token: data.token, user });
      }
      setForm({ current_password: "", new_password: "", confirm: "" });
      setState({ busy: false, ok: data.message, error: "" });
    } catch (err) {
      setState({ busy: false, ok: "", error: err.message });
    }
  };
  const logout = () => { clearSession(); navigate("/"); };

  return (
    <AppShell role={user.role || "employee"} section="Settings">
      <PageHead eyebrow="Your workspace" title="Settings" subtitle="Your profile, appearance and password." />
      <div className="stack">
        <div className="card">
          <div className="card-head"><h3 className="card-title">Profile</h3></div>
          <dl className="profile-grid">
            <div><dt>Name</dt><dd>{user.name}</dd></div>
            <div><dt>E-mail</dt><dd>{user.email}</dd></div>
            <div><dt>Phone</dt><dd>{user.phone}</dd></div>
            <div><dt>Username</dt><dd>{user.username}</dd></div>
            {user.employee_id && <div><dt>Employee ID</dt><dd>{user.employee_id}</dd></div>}
            <div><dt>Role</dt><dd style={{ textTransform: "capitalize" }}>{user.role}</dd></div>
          </dl>
        </div>

        <div className="card">
          <div className="card-head"><h3 className="card-title">Appearance</h3><p className="card-sub">Your choice is remembered on this device.</p></div>
          <div className="theme-choice">
            <button className={theme === "dark" ? "on" : ""} onClick={() => setTheme("dark")}><Icon name="moon" size={18} /> Dark</button>
            <button className={theme === "light" ? "on" : ""} onClick={() => setTheme("light")}><Icon name="sun" size={18} /> Light</button>
          </div>
        </div>

        <form className="card" onSubmit={submit}>
          <div className="card-head"><h3 className="card-title">Change password</h3><p className="card-sub">At least 8 characters.</p></div>
          <div className="form-grid">
            <div className="field"><label htmlFor="cp">Current password</label>
              <input id="cp" name="current_password" type="password" className="input" value={form.current_password} onChange={set} autoComplete="current-password" required /></div>
            <div className="field"><label htmlFor="np">New password</label>
              <input id="np" name="new_password" type="password" className="input" minLength={8} value={form.new_password} onChange={set} autoComplete="new-password" required /></div>
            <div className="field"><label htmlFor="cf">Confirm new password</label>
              <input id="cf" name="confirm" type="password" className="input" minLength={8} value={form.confirm} onChange={set} autoComplete="new-password" required /></div>
          </div>
          <div className="mt stack">
            {state.error && <Alert tone="error">{state.error}</Alert>}
            {state.ok && <Alert tone="success">{state.ok}</Alert>}
            <div><button className="btn btn-primary" disabled={state.busy}>{state.busy ? <><Spinner /> Saving…</> : "Update password"}</button></div>
          </div>
        </form>

        <div className="card">
          <div className="card-head row">
            <div><h3 className="card-title">Session</h3><p className="card-sub">Sign out of this device.</p></div>
            <button className="btn btn-secondary" onClick={logout}><Icon name="logout" size={16} /> Log out</button>
          </div>
        </div>
      </div>
    </AppShell>
  );
}

export default Settings;
