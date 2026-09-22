import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { apiJson } from "../api";
import AuthLayout from "../components/AuthLayout";
import { Alert, Spinner } from "../components/ui";

function Signup({ role }) {
  const navigate = useNavigate();
  const employee = role === "employee";
  const [form, setForm] = useState({ name: "", email: "", phone: "", username: "", password: "", employee_id: "", invite_code: "" });
  const [error, setError] = useState({ message: "", list: [] });
  const [done, setDone] = useState(false);
  const [loading, setLoading] = useState(false);

  const set = (e) => setForm((f) => ({ ...f, [e.target.name]: e.target.value }));

  const submit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError({ message: "", list: [] });
    try {
      await apiJson("/api/auth/signup", { method: "POST", body: JSON.stringify({ ...form, role }) });
      setDone(true);
      setTimeout(() => navigate(employee ? "/employee-login" : "/customer-login"), 1400);
    } catch (err) {
      setError({ message: err.message, list: err.list });
    } finally {
      setLoading(false);
    }
  };

  const input = (name, label, props = {}) => {
    const { optional, ...rest } = props;
    return (
      <div className="field">
        <label htmlFor={`su-${name}`}>{label}{optional && <span className="opt">(optional)</span>}</label>
        <input id={`su-${name}`} name={name} className="input" value={form[name]} onChange={set}
          required={!optional} {...rest} />
      </div>
    );
  };

  return (
    <AuthLayout role={role} title={employee ? "Employee registration" : "Create your account"}
      subtitle={employee ? "An invite code is only needed if your bank requires one." : "It takes a minute."}
      footer={<p className="auth-switch">Already registered? <Link to={employee ? "/employee-login" : "/customer-login"}>Sign in</Link></p>}>
      <form onSubmit={submit} className="stack" style={{ gap: 14 }}>
        {input("name", "Full name", { autoComplete: "name", autoFocus: true })}
        {input("email", "E-mail", { type: "email", autoComplete: "email" })}
        {input("phone", "Phone number", { type: "tel", autoComplete: "tel" })}
        {employee && input("employee_id", "Bank employee ID", { placeholder: "e.g. BANK1001" })}
        {employee && input("invite_code", "Employee invite code", { type: "password", autoComplete: "off", optional: true, placeholder: "Leave blank if you don't have one" })}
        {input("username", "Username", { autoComplete: "username", placeholder: "3–32 letters, numbers, . _ -" })}
        {input("password", "Password", { type: "password", minLength: 8, autoComplete: "new-password", placeholder: "At least 8 characters" })}
        {error.message && (
          <Alert tone="error" title={error.list.length > 1 ? "Please check the following:" : undefined} items={error.list}>
            {error.list.length > 1 ? null : error.message}
          </Alert>
        )}
        {done && <Alert tone="success">Account created. Taking you to sign in…</Alert>}
        <button className="btn btn-primary btn-block btn-lg" disabled={loading || done}>
          {loading ? <><Spinner /> Creating account…</> : "Create account"}
        </button>
      </form>
    </AuthLayout>
  );
}

export default Signup;
