import { Link } from "react-router-dom";
import { Brand } from "./AppShell";
import Icon from "./Icon";
import ThemeToggle from "./ThemeToggle";

const POINTS = {
  employee: ["Score applicants in seconds, with a clear recommendation", "See exactly why the model decided", "Review fairness and model quality in one place"],
  customer: ["Check your credit risk privately, nothing is stored", "Understand what helps and hurts your score", "See which changes could raise it"],
};

function AuthLayout({ role, title, subtitle, children, footer }) {
  return (
    <div className="auth">
      <aside className="auth-side">
        <Brand />
        <div>
          <span className="eyebrow">{role === "employee" ? "Employee portal" : "Customer portal"}</span>
          <h2>{role === "employee" ? "Credit decisions you can explain." : "Know where you stand."}</h2>
          <p>{role === "employee"
            ? "An explainable, fairness-checked credit-risk scorecard for loan officers."
            : "A clear, plain-language view of your credit risk and how to improve it."}</p>
          <ul className="auth-points">
            {POINTS[role].map((p) => <li key={p}><Icon name="checkCircle" size={18} />{p}</li>)}
          </ul>
        </div>
        <small style={{ color: "var(--muted)" }}>Demonstration system · synthetic data</small>
      </aside>
      <main className="auth-main">
        <div className="auth-card">
          <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: 8 }}><ThemeToggle /></div>
          <h1>{title}</h1>
          <p>{subtitle}</p>
          {children}
          {footer}
          <Link to="/" className="auth-back">← Back to home</Link>
        </div>
      </main>
    </div>
  );
}

export default AuthLayout;
