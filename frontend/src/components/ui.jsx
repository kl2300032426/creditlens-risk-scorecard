import Icon from "./Icon";

export function Spinner({ dark = false }) {
  return <span className={`spinner${dark ? " dark" : ""}`} role="status" aria-label="Loading" />;
}

export function Badge({ tone = "gray", size, children }) {
  return <span className={`badge badge-${tone}${size === "lg" ? " badge-lg" : ""}`}>{children}</span>;
}

export function Alert({ tone = "error", title, items, children }) {
  return (
    <div className={`alert alert-${tone}`} role={tone === "error" ? "alert" : "status"}>
      <div>
        {title && <strong>{title}</strong>}
        {children && <div>{children}</div>}
        {items?.length > 1 && <ul>{items.map((t) => <li key={t}>{t}</li>)}</ul>}
      </div>
    </div>
  );
}

export function PageHead({ eyebrow, title, subtitle, actions }) {
  return (
    <div className="page-head">
      <div>
        {eyebrow && <span className="eyebrow">{eyebrow}</span>}
        <h1>{title}</h1>
        {subtitle && <p>{subtitle}</p>}
      </div>
      {actions && <div className="page-actions">{actions}</div>}
    </div>
  );
}

export function KpiCard({ icon, label, value, unit, delta, deltaGoodWhenDown = false, note }) {
  const has = delta !== null && delta !== undefined;
  const good = has && (deltaGoodWhenDown ? delta <= 0 : delta >= 0);
  return (
    <div className="card kpi">
      <div className="kpi-top">
        <span className="kpi-icon"><Icon name={icon} size={22} /></span>
        <div>
          <div className="kpi-label">{label}</div>
          <div className="kpi-value" style={String(value).length > 8 ? { fontSize: 24 } : undefined}>{value}{unit && <small>{unit}</small>}</div>
        </div>
      </div>
      <div className="kpi-delta">
        {has
          ? <><span className={good ? "up" : "down"}>{delta >= 0 ? "↗" : "↘"} <b>{delta > 0 ? "+" : ""}{delta}%</b></span> vs last month</>
          : note || "No earlier month to compare"}
      </div>
    </div>
  );
}
