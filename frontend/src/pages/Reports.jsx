import { useState } from "react";
import { downloadFile } from "../api";
import AppShell from "../components/AppShell";
import Icon from "../components/Icon";
import { Alert, Badge, PageHead, Spinner } from "../components/ui";
import { useApi } from "../lib/hooks";
import { bandTone, dateTime } from "../lib/format";

const pct = (x, d = 1) => `${(x * 100).toFixed(d)}%`;

function Reports() {
  const { data: r, error, loading } = useApi("/api/report");
  const [dl, setDl] = useState({ busy: false, error: "" });
  const m = r?.model;
  const t = r?.test_metrics;
  const rules = m?.scorecard?.recommendation_rules;
  const low = r ? Math.min(...r.comparison.map((c) => c.cv_auc)) - 0.01 : 0;
  const high = r ? Math.max(...r.comparison.map((c) => c.cv_auc)) + 0.004 : 1;

  const exportCsv = async () => {
    setDl({ busy: true, error: "" });
    try {
      await downloadFile("/api/assessments/export.csv", "creditlens-assessments.csv");
      setDl({ busy: false, error: "" });
    } catch (err) {
      setDl({ busy: false, error: err.message });
    }
  };

  return (
    <AppShell role="employee" section="Reports">
      <PageHead eyebrow="Model governance" title="Reports"
        subtitle="How the scorecard was built, how well it works, and the data behind it. Export or print for your records."
        actions={<>
          <button className="btn btn-secondary" onClick={exportCsv} disabled={dl.busy}>
            {dl.busy ? <Spinner dark /> : <Icon name="download" size={16} />} Download assessments (CSV)
          </button>
          <button className="btn btn-primary" onClick={() => window.print()}><Icon name="printer" size={16} /> Print / save as PDF</button>
        </>} />

      {dl.error && <div className="mt"><Alert tone="error">{dl.error}</Alert></div>}
      {loading && <div className="loading-block"><Spinner dark /></div>}
      {error && <Alert tone="error">{error}</Alert>}

      {r && (
        <div className="stack">
          <div className="card">
            <div className="card-head row">
              <div><h2 className="card-title" style={{ fontSize: 22 }}>{m.model_name}</h2><p className="card-sub">Version {m.model_version} · trained {dateTime(m.trained_at)}</p></div>
              <Badge tone="blue" size="lg">Champion model</Badge>
            </div>
            {t && (
              <div className="stat-list">
                <div className="stat"><b>{t.roc_auc.toFixed(3)}</b><span>ROC-AUC</span></div>
                <div className="stat"><b>{t.gini.toFixed(3)}</b><span>Gini</span></div>
                <div className="stat"><b>{t.ks.toFixed(3)}</b><span>KS statistic</span></div>
                <div className="stat"><b>{pct(t.accuracy)}</b><span>Accuracy</span></div>
                <div className="stat"><b>{t.brier.toFixed(3)}</b><span>Brier (lower is better)</span></div>
              </div>
            )}
            <div className="callout mt"><strong>Why this model: </strong>{r.selection_reason}
              {r.original_baseline && <> The original project model scored AUC {r.original_baseline.roc_auc.toFixed(3)} and accuracy {pct(r.original_baseline.accuracy)} on the same test set.</>}
            </div>
          </div>

          <div className="card">
            <div className="card-head"><h3 className="card-title">Model comparison</h3><p className="card-sub">Five models were tuned and compared with cross-validation on the training data (ROC-AUC, higher is better). The test set was used once, for the champion.</p></div>
            {r.comparison.map((c) => (
              <div className={`model-row${c.champion ? " champion" : ""}`} key={c.name}>
                <span className="mname">{c.name}{c.champion && <> <Badge tone="blue">Champion</Badge></>}</span>
                <div className="track"><div className={`fill ${c.champion ? "blue" : "gray"}`} style={{ width: `${((c.cv_auc - low) / (high - low)) * 100}%` }} /></div>
                <span className="score">{c.cv_auc.toFixed(4)}</span>
              </div>
            ))}
            <div className="table-wrap mt">
              <table className="table">
                <thead><tr><th>Model</th><th className="num">CV AUC</th><th className="num">CV KS</th><th className="num">CV Brier</th><th className="num">Test AUC</th><th className="num">Test accuracy</th></tr></thead>
                <tbody>{r.comparison.map((c) => (
                  <tr key={c.name}><td className="name">{c.name}</td>
                    <td className="num">{c.cv_auc.toFixed(4)} ± {c.cv_auc_std.toFixed(4)}</td><td className="num">{c.cv_ks.toFixed(3)}</td>
                    <td className="num">{c.cv_brier.toFixed(4)}</td><td className="num">{c.test_auc.toFixed(4)}</td><td className="num">{pct(c.test_accuracy)}</td></tr>
                ))}</tbody>
              </table>
            </div>
          </div>

          <div className="grid grid-2">
            <div className="card">
              <div className="card-head"><h3 className="card-title">How the score and recommendation work</h3></div>
              <p>The scorecard score runs from <b style={{ color: "var(--ink)" }}>{m.scorecard.score_min}</b> to <b style={{ color: "var(--ink)" }}>{m.scorecard.score_max}</b>. Every {m.scorecard.points_to_double_odds} points doubles the odds of a good customer. The 0–100 risk score on screen is the chance of good credit.</p>
              <div className="mt">
                {m.scorecard.risk_bands.map((b) => (
                  <div className="bar-row" key={b.name} style={{ gridTemplateColumns: "120px 1fr" }}>
                    <Badge tone={bandTone(b.name)}>{b.name}</Badge><span>Default probability up to {Math.round(b.max_pd * 100)}%</span>
                  </div>
                ))}
              </div>
              {rules && (
                <ul className="check-list mt">
                  <li><Badge tone="green">Approve</Badge> at {Math.round(rules.approve_at_good_probability * 100)}%+ chance of good credit and affordable EMI</li>
                  <li><Badge tone="amber">Review</Badge> between {Math.round(rules.review_at_good_probability * 100)}% and {Math.round(rules.approve_at_good_probability * 100)}%</li>
                  <li><Badge tone="red">Decline</Badge> below {Math.round(rules.review_at_good_probability * 100)}%</li>
                  <li><span className="tag">EMI cap</span> all EMIs within {Math.round(rules.max_emi_share_of_income * 100)}% of income, {Math.round(rules.assumed_annual_rate * 100)}% interest assumed</li>
                </ul>
              )}
            </div>
            <div className="card">
              <div className="card-head"><h3 className="card-title">Moving the approval cut-off</h3><p className="card-sub">A stricter cut-off approves fewer people and lowers the share of bad loans.</p></div>
              <div className="table-wrap">
                <table className="table">
                  <thead><tr><th>Cut-off</th><th className="num">Approved</th><th className="num">Bad loans among approved</th></tr></thead>
                  <tbody>{r.thresholds.map((x) => (
                    <tr key={x.threshold} style={x.threshold === m.threshold ? { background: "var(--card-hi)" } : undefined}>
                      <td className="name nowrap">{Math.round(x.threshold * 100)}% {x.threshold === m.threshold && <Badge tone="blue">Current</Badge>}</td>
                      <td className="num">{pct(x.approval_rate, 0)}</td><td className="num">{pct(x.bad_rate_among_approved)}</td></tr>
                  ))}</tbody>
                </table>
              </div>
            </div>
          </div>

          {r.spark && (
            <div className="card">
              <div className="card-head row">
                <div><h3 className="card-title">Apache Spark cross-check</h3><p className="card-sub">Data checks, feature preparation and an independent model run on Spark {r.spark.spark_version}.</p></div>
                <Badge tone={r.spark.feature_parity.identical ? "green" : "amber"}>{r.spark.feature_parity.identical ? "Features match exactly" : "Features differ"}</Badge>
              </div>
              <div className="stat-list">
                <div className="stat"><b>{r.spark.spark_model.test_auc}</b><span>Spark MLlib AUC</span></div>
                <div className="stat"><b>{r.spark.sklearn_champion?.test_auc}</b><span>scikit-learn AUC</span></div>
                <div className="stat"><b>{r.spark.data_quality.rows.toLocaleString("en-IN")}</b><span>Rows checked</span></div>
                <div className="stat"><b>{Object.values(r.spark.data_quality.checks).reduce((a, b) => a + b, 0)}</b><span>Data issues found</span></div>
              </div>
              <p className="hint mt">Both frameworks train the same logistic regression on the same split, so agreeing results are a strong sign the pipeline is correct.</p>
            </div>
          )}
          <div className="callout warn"><strong>Read this before relying on the numbers. </strong>The data is synthetic and the good/bad split is artificial. Re-run training and the fairness audit on real data before any real use.</div>
        </div>
      )}
    </AppShell>
  );
}

export default Reports;
