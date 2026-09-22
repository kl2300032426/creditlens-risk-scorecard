import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { API_URL, apiJson, saveSession } from "../api";
import AuthLayout from "../components/AuthLayout";
import { Alert, Spinner } from "../components/ui";
import { useApi } from "../lib/hooks";

function ServerStatus() {
  const { data, error, loading } = useApi("/api/health");
  if (loading) return <div className="status-pill"><i /> Checking the server…</div>;
  if (error) {
    return (
      <>
        <div className="status-pill down"><i /> Server not reachable</div>
        <Alert tone="error" title="Cannot connect to the backend">
          {error} From the <code>backend</code> folder run <code>python app.py</code>, then reload this page.
        </Alert>
      </>
    );
  }
  return <div className="status-pill ok"><i /> Server connected · {data.model}</div>;
}

function Login({ role }) {
  const navigate = useNavigate();
  const employee = role === "employee";
  const [id, setId] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const data = await apiJson("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ role, username: id.trim(), employee_id: employee ? id.trim() : undefined, password }),
      });
      saveSession(data);
      navigate(employee ? "/employee-dashboard" : "/customer-dashboard");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthLayout role={role} title={employee ? "Employee sign in" : "Customer sign in"}
      subtitle={employee ? "Use your bank employee ID and password." : "Use the username you registered with."}
      footer={<>
        <p className="auth-switch">New here? <Link to={employee ? "/employee-signup" : "/customer-signup"}>Create an account</Link></p>
        {employee && <div className="demo-hint">Employee ID is not case sensitive. Accounts can also be created by an administrator with <code>python manage.py create-employee</code>.</div>}
      </>}>
      <ServerStatus />
      <form onSubmit={submit} className="stack" style={{ gap: 16 }}>
        <div className="field">
          <label htmlFor="login-id">{employee ? "Employee ID" : "Username"}</label>
          <input id="login-id" className="input" value={id} onChange={(e) => setId(e.target.value)}
            autoComplete="username" placeholder={employee ? "e.g. BANK1001" : "your username"} required autoFocus />
        </div>
        <div className="field">
          <label htmlFor="login-password">Password</label>
          <input id="login-password" className="input" type="password" value={password}
            onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required />
        </div>
        {error && <Alert tone="error">{error}</Alert>}
        <button className="btn btn-primary btn-block btn-lg" disabled={loading}>
          {loading ? <><Spinner /> Signing in…</> : "Sign in"}
        </button>
      </form>
      <p className="hint" style={{ marginTop: 14 }}>API: {API_URL}</p>
    </AuthLayout>
  );
}

export default Login;
