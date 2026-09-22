import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { getUser } from "../api";
import AppShell from "../components/AppShell";
import AreaChart from "../components/AreaChart";
import Donut from "../components/Donut";
import { Alert, Badge, KpiCard, PageHead, Spinner } from "../components/ui";
import { useApi } from "../lib/hooks";
import { bandTone, compact, greeting, recommendationInfo, rupees, shortDateTime } from "../lib/format";

const ACTIONS = ["approve", "approve_reduced", "review", "decline"];
const TONE_COLOR = { green: "var(--green)", amber: "var(--amber)", red: "var(--red)", blue: "var(--blue-hi)" };

function EmployeeDashboard() {
  const navigate = useNavigate();
  const user = getUser() || {};
  const first = (user.name || "there").split(" ")[0];
  const [range, setRange] = useState("6m");
  const { data, error, loading } = useApi("/api/assessments/summary");
  const s = data?.summary;
  const ch = s?.changes_vs_previous_30_days || {};
  const today = new Date().toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric", year: "numeric" });

  const band = (...names) => names.reduce((a, n) => a + (s?.by_band?.[n] || 0), 0);
  const segments = s ? [
    { label: "Low Risk", value: band("Very Low", "Low"), color: TONE_COLOR.green },
    { label: "Medium Risk", value: band("Medium"), color: TONE_COLOR.amber },
    { label: "High Risk", value: band("High", "Very High"), color: TONE_COLOR.red },
  ] : [];

  return (
    <AppShell role="employee" section="Dashboard">
      <PageHead eyebrow={today} title={`${greeting()}, ${first}.`}
        subtitle="Here is what is happening across your credit portfolio."
        actions={<Link className="btn btn-primary btn-lg" to="/employee-reports"><span aria-hidden="true">▤</span> Generate report</Link>} />

      {loading && <div className="loading-block"><Spinner dark /></div>}
      {error && <Alert tone="error">{error}</Alert>}

      {s && s.total === 0 && (
        <div className="empty">
          <h3>No applications yet</h3>
          <p>Run your first assessment to see totals, risk levels and trends here.</p>
          <Link className="btn btn-primary" to="/employee-assess">Start an assessment</Link>
        </div>
      )}

      {s && s.total > 0 && (
        <div className="stack">
          <div className="grid grid-4">
            <KpiCard icon="dashboard" label="Total applications" value={s.total.toLocaleString("en-IN")} delta={ch.total} />
            <KpiCard icon="checkCircle" label="Approved" value={s.approved.toLocaleString("en-IN")} delta={ch.approved} />
            <KpiCard icon="alert" label="High risk" value={s.high_risk.toLocaleString("en-IN")} delta={ch.high_risk} deltaGoodWhenDown />
            <KpiCard icon="activity" label="Average loan amount" value={rupees(s.average_loan)} delta={ch.avg_loan} />
          </div>

          <div className="grid grid-wide">
            <div className="card">
              <div className="chart-head">
                <div><h3 className="card-title">Applications over time</h3><p className="card-sub">{range === "6m" ? "Monthly" : "Daily"} application volume</p></div>
                <select className="select" value={range} onChange={(e) => setRange(e.target.value)} aria-label="Time range">
                  <option value="6m">Last 6 months</option>
                  <option value="30d">Last 30 days</option>
                </select>
              </div>
              <div className="mt">
                {range === "6m"
                  ? <AreaChart data={s.monthly.map((m) => ({ label: m.label, count: m.count }))} />
                  : <AreaChart every={5} data={s.daily.map((d) => ({ label: new Date(`${d.day}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short" }), count: d.count }))} />}
              </div>
            </div>
            <div className="card">
              <h3 className="card-title">Risk distribution</h3>
              <p className="card-sub">Across all applications</p>
              <Donut segments={segments} centerValue={compact(s.total)} centerLabel="applications" />
              <div className="legend-list">
                {segments.map((seg) => (
                  <div className="legend-item" key={seg.label}>
                    <i style={{ background: seg.color }} />{seg.label}
                    <b>{Math.round((seg.value / s.total) * 100)}%</b>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="grid grid-wide">
            <div className="card">
              <div className="card-head row">
                <div><h3 className="card-title">Recent assessments</h3><p className="card-sub">The latest applications your team has scored.</p></div>
                <Link to="/employee-predictions" className="btn btn-secondary btn-sm">View all</Link>
              </div>
              <div className="table-wrap">
                <table className="table tight">
                  <thead><tr><th>Customer</th><th className="num">Score</th><th>Risk</th><th>Recommendation</th><th>When</th></tr></thead>
                  <tbody>
                    {s.recent.map((r) => (
                      <tr key={r.id} className="clickable" onClick={() => navigate(`/employee-predictions/${r.id}`)}>
                        <td className="name">{r.customer_name}</td>
                        <td className="num">{r.risk_score}</td>
                        <td><Badge tone={bandTone(r.risk_band)}>{r.risk_band}</Badge></td>
                        <td><Badge tone={recommendationInfo(r.recommendation).tone}>{recommendationInfo(r.recommendation).label}</Badge></td>
                        <td className="nowrap">{shortDateTime(r.created_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
            <div className="card">
              <h3 className="card-title">Recommendations</h3>
              <p className="card-sub">What the scorecard advised.</p>
              <div className="mt">
                {ACTIONS.map((a) => {
                  const n = s.by_recommendation[a] || 0;
                  const info = recommendationInfo(a);
                  return (
                    <div className="bar-row" key={a} style={{ gridTemplateColumns: "150px 1fr 32px" }}>
                      <span>{info.label}</span>
                      <div className="track"><div className={`fill ${info.tone}`} style={{ width: `${(n / s.total) * 100}%` }} /></div>
                      <span className="num">{n}</span>
                    </div>
                  );
                })}
              </div>
              <p className="fine">Average score {s.average_score} / 900 · average default probability {s.average_pd}%</p>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}

export default EmployeeDashboard;
