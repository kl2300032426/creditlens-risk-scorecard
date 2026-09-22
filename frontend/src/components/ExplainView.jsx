import Icon from "./Icon";
import { Badge } from "./ui";

// Why the model decided: feature importance, positive and risk factors, key reason, advice, what-if.
function ExplainView({ result, code }) {
  const items = [...(result.explanation || [])].sort((a, b) => Math.abs(b.impact) - Math.abs(a.impact));
  const total = items.reduce((a, i) => a + Math.abs(i.impact), 0) || 1;
  const share = (i) => Math.round((Math.abs(i.impact) / total) * 100);
  const positive = items.filter((i) => i.direction === "reduces_risk");
  const negative = items.filter((i) => i.direction !== "reduces_risk");
  const top = items.slice(0, 7);
  const peak = Math.max(0.01, ...top.map((i) => Math.abs(i.impact)));

  let headline = "The model found no single dominant factor.";
  if (positive[0] && negative[0]) headline = `${positive[0].feature} helps the most, while ${negative[0].feature} holds the score back.`;
  else if (positive[0]) headline = `${positive[0].feature} is the strongest factor supporting this prediction.`;
  else if (negative[0]) headline = `${negative[0].feature} is the main factor holding this score back.`;

  return (
    <div className="stack">
      <div className="grid grid-wide">
        <div className="card">
          <div className="card-head row">
            <div>
              <h3 className="card-title">Feature importance</h3>
              <p className="card-sub">Contribution to the risk score</p>
            </div>
            {code && <Badge tone="gray">Applicant {code}</Badge>}
          </div>
          <div role="img" aria-label="Feature importance bars">
            {top.map((i) => (
              <div className="imp-row" key={i.feature}>
                <span className="imp-name">{i.feature}</span>
                <div className="imp-plot">
                  <div className={`imp-bar ${i.direction === "reduces_risk" ? "pos" : "neg"}`}
                    style={{ width: `${Math.max(4, (Math.abs(i.impact) / peak) * 100)}%` }} />
                </div>
              </div>
            ))}
          </div>
          <div className="imp-legend">
            <span><i style={{ background: "var(--blue-hi)" }} />Positive influence</span>
            <span><i style={{ background: "var(--red)" }} />Risk influence</span>
          </div>
        </div>

        <div className="stack">
          <div className="card factor-card good">
            <h3><Icon name="checkCircle" size={22} /> Positive factors</h3>
            {positive.length === 0 && <p className="fine">Nothing is clearly helping this profile.</p>}
            {positive.slice(0, 4).map((i) => (
              <div className="factor-item" key={i.feature}>
                <span>{i.feature}<span className="why">{i.reason}</span></span><b>+{share(i)}%</b>
              </div>
            ))}
          </div>
          <div className="card factor-card bad">
            <h3><Icon name="alert" size={22} /> Risk factors</h3>
            {negative.length === 0 && <p className="fine">No factors are hurting this profile.</p>}
            {negative.slice(0, 4).map((i) => (
              <div className="factor-item" key={i.feature}>
                <span>{i.feature}<span className="why">{i.reason}</span></span><b>−{share(i)}%</b>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="banner">
        <span className="b-ico"><Icon name="sparkles" size={22} /></span>
        <div className="b-body">
          <span className="eyebrow">Key reason</span>
          <strong>{headline}</strong>
          <p>{result.recommendation?.detail}</p>
        </div>
      </div>

      <div className="grid grid-2">
        <div className="card">
          <div className="card-head"><h3 className="card-title">How to improve</h3><p className="card-sub">Steps that address what is hurting the score.</p></div>
          <ol className="tips">
            {result.improvement_advice?.map((tip, n) => <li key={tip}><span className="n">{n + 1}</span><span>{tip}</span></li>)}
          </ol>
        </div>
        <div className="card">
          <div className="card-head"><h3 className="card-title">What could raise the score</h3><p className="card-sub">The model re-scored the profile after one change at a time.</p></div>
          {result.what_if?.length ? (
            <div className="whatif">
              {result.what_if.map((w) => (
                <div className="whatif-item" key={w.change}>
                  <div>{w.change}<small>New score {w.new_score} · {w.new_good_credit_probability}% chance of good credit</small></div>
                  <strong>+{w.score_gain}</strong>
                </div>
              ))}
            </div>
          ) : <p className="fine">No single change would move the score noticeably.</p>}
        </div>
      </div>
      <p className="disclaimer">{result.disclaimer} “Share” percentages show how much each factor contributed to the decision.</p>
    </div>
  );
}

export default ExplainView;
