import AppShell from "../components/AppShell";
import { Alert, Badge, PageHead, Spinner } from "../components/ui";
import { useApi } from "../lib/hooks";

const pct = (x, d = 1) => `${(x * 100).toFixed(d)}%`;
const LABELS = { sex: "sex", age_group: "age group" };

function Verdict({ ok, children }) {
  return <Badge tone={ok ? "green" : "amber"}>{children}</Badge>;
}

function FairnessCard({ attribute, block }) {
  const s = block.summary;
  return (
    <div className="card">
      <div className="card-head row">
        <div>
          <h3 className="card-title">Outcomes by {LABELS[attribute] || attribute}</h3>
          <p className="card-sub">Same model, same cut-off. Do the results look alike across groups?</p>
        </div>
        <Badge tone={s.verdict === "PASS" ? "green" : "amber"} size="lg">{s.verdict === "PASS" ? "Passes checks" : "Needs review"}</Badge>
      </div>
      <div className="table-wrap">
        <table className="table">
          <thead><tr>
            <th>Group</th><th className="num">Customers</th><th className="num">Approved</th>
            <th className="num" title="Good customers who were approved">Good approved</th>
            <th className="num" title="Bad customers who were approved">Bad approved</th><th className="num">Avg score</th>
          </tr></thead>
          <tbody>
            {block.groups.map((g) => (
              <tr key={g.group}>
                <td className="name">{g.group}</td><td className="num">{g.n}</td><td className="num">{pct(g.approval_rate)}</td>
                <td className="num">{pct(g.tpr_good_approved)}</td><td className="num">{pct(g.fpr_bad_approved)}</td>
                <td className="num">{Math.round(g.mean_score)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="metric-pills">
        <Verdict ok={s.passes_parity_gap}>Approval-rate gap {pct(s.demographic_parity_gap)} (limit 10%)</Verdict>
        <Verdict ok={s.passes_four_fifths}>Impact ratio {s.disparate_impact_ratio.toFixed(2)} (needs ≥ 0.80)</Verdict>
        <Verdict ok={s.passes_equalized_odds}>Error-rate gap {pct(s.equalized_odds_gap)} (limit 10%)</Verdict>
      </div>
      <p className="hint">Approval-rate gap 95% confidence range: {pct(s.parity_gap_95ci[0])} to {pct(s.parity_gap_95ci[1])}. Small groups are noisy.</p>
    </div>
  );
}

function Fairness() {
  const { data: r, error, loading } = useApi("/api/report");
  const f = r?.fairness;
  return (
    <AppShell role="employee" section="Fairness">
      <PageHead eyebrow="Responsible AI" title="Fairness"
        subtitle="Does the model treat different groups of customers alike? Sex and age are never used to score anyone." />
      {loading && <div className="loading-block"><Spinner dark /></div>}
      {error && <Alert tone="error">{error}</Alert>}
      {r && !f && <div className="empty"><h3>No fairness report yet</h3><p>Run <code>python -m ml.fairness</code> in the backend folder.</p></div>}
      {f && (
        <div className="stack">
          <div className="callout"><strong>In plain words. </strong>
            Sex and age are removed from the model. This audit still measures the results for each group, and tests whether the other
            inputs could act as a hidden stand-in for sex or age.
          </div>
          {Object.entries(f.attributes).map(([name, block]) => <FairnessCard key={name} attribute={name} block={block} />)}
          <div className="card">
            <div className="card-head"><h3 className="card-title">Hidden stand-in (proxy) test</h3>
              <p className="card-sub">A separate model tries to guess sex or age from the scoring inputs. A result near 0.50 means the inputs carry no such information.</p></div>
            <ul className="check-list">
              {f.proxy_tests.map((p) => (
                <li key={p.attribute}><Verdict ok={p.auc_predicting_attribute < 0.6}>AUC {p.auc_predicting_attribute.toFixed(3)}</Verdict>
                  <span><strong style={{ color: "var(--ink)" }}>{p.attribute}</strong>: {p.verdict}</span></li>
              ))}
            </ul>
          </div>
          <div className="callout warn"><strong>Limit. </strong>The data is synthetic, so a clean result does not prove a real portfolio would be fair. Repeat this audit on real data before any real use.</div>
        </div>
      )}
    </AppShell>
  );
}

export default Fairness;
