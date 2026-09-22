import { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { clearSession, getUser } from "../api";
import { initials } from "../lib/format";
import Icon from "./Icon";
import Notifications from "./Notifications";
import ThemeToggle from "./ThemeToggle";

const NAV = {
  employee: [
    ["/employee-dashboard", "Dashboard", "dashboard"],
    ["/employee-assess", "Credit assessment", "clipboard"],
    ["/employee-predictions", "Predictions", "target"],
    ["/employee-explainability", "Explainability", "sparkles"],
    ["/employee-fairness", "Fairness", "scale"],
    ["/employee-reports", "Reports", "file"],
    ["/employee-settings", "Settings", "gear"],
  ],
  customer: [
    ["/customer-dashboard", "Credit check", "clipboard"],
    ["/customer-settings", "Settings", "gear"],
  ],
};

export function Brand({ to = "/" }) {
  return (
    <Link to={to} className="brand" aria-label="CreditLens home">
      <span className="brand-mark"><Icon name="shield" size={20} /></span>
      creditlens
    </Link>
  );
}

function AppShell({ role, section, children }) {
  const navigate = useNavigate();
  const user = getUser() || {};
  const [open, setOpen] = useState(() => window.innerWidth > 960);
  const [query, setQuery] = useState("");
  const narrow = () => window.innerWidth <= 960;

  const logout = () => {
    clearSession();
    navigate("/");
  };
  const search = (e) => {
    e.preventDefault();
    navigate(`/employee-predictions?q=${encodeURIComponent(query.trim())}`);
  };

  return (
    <div className={`shell ${open ? "sidebar-open" : "sidebar-closed"}`}>
      <aside className="sidebar" aria-label="Sidebar">
        <div className="sb-top">
          <Brand to={role === "employee" ? "/employee-dashboard" : "/customer-dashboard"} />
          <button className="sb-close" onClick={() => setOpen(false)} aria-label="Close menu"><Icon name="x" size={18} /></button>
        </div>
        <div className="sb-workspace">Workspace demo</div>
        <nav className="sb-nav" aria-label="Main">
          {NAV[role].map(([to, label, icon]) => (
            <NavLink key={to} to={to} className={({ isActive }) => `sb-link${isActive ? " active" : ""}`}
              onClick={() => narrow() && setOpen(false)}>
              <Icon name={icon} size={20} />{label}
            </NavLink>
          ))}
        </nav>
        <div className="trust-card">
          <div className="t-ico"><Icon name="dollar" size={22} /></div>
          <strong>Trust, by design.</strong>
          <p>Every decision should be clear and responsible.</p>
          <Link className="btn btn-light btn-sm" to="/approach">Learn about our approach <Icon name="arrow" size={15} /></Link>
        </div>
        <div className="sb-user">
          <span className="avatar">{initials(user.name)}</span>
          <div className="sb-user-meta">
            <strong>{user.name || "User"}</strong>
            <small>{role === "employee" ? "Risk analyst" : "Customer"}</small>
          </div>
          <button className="icon-btn" style={{ width: 36, height: 36 }} onClick={logout} aria-label="Log out" title="Log out">
            <Icon name="logout" size={17} />
          </button>
        </div>
      </aside>
      <div className="sb-backdrop" onClick={() => setOpen(false)} />

      <div className="main">
        <header className="topbar">
          <div>
            <button className="icon-btn" onClick={() => setOpen(!open)} aria-label="Toggle menu"><Icon name="menu" size={20} /></button>
          </div>
          <div className="crumb">
            <small>Workspace / <b>{section}</b></small>
            <strong>{section}</strong>
          </div>
          <div className="tb-right">
            {role === "employee" && (
              <form className="search" onSubmit={search} role="search">
                <Icon name="search" size={17} />
                <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search anything…" aria-label="Search applicants" />
              </form>
            )}
            <ThemeToggle />
            {role === "employee" && <Notifications />}
          </div>
        </header>
        <main className="content">{children}</main>
      </div>
    </div>
  );
}

export default AppShell;
