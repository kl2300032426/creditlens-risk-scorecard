import { Link } from "react-router-dom";
import Icon from "./Icon";
import Ring from "./Ring";
import { Badge } from "./ui";
import { bandTone, percent, recommendationInfo, riskLabel, rupees } from "../lib/format";

// The prediction: recommendation, risk score ring, default probability and an applicant snapshot.
function PredictionView({ result, applicant, explainPath }) {
  const reco = result.recommendation || {};
  const info = recommendationInfo(reco.action);
  const tone = bandTone(result.risk_band);
  const score100 = Math.round(result.good_credit_probability);
  const verified = ["identity_verified", "address_verified", "employment_verified", "background_verified"]
    .every((k) => Boolean(Number(applicant?.[k])));

  return (
    <div className="stack">
      <div className="card result-hero">
        <div>
          <h2>{info.title}</h2>
          <p className="desc">{reco.headline} {reco.detail}</p>
          <Badge tone={tone} size="lg">{riskLabel(result.risk_band)}</Badge>
          <dl className="reco-facts">
            <div><dt>Amount requested</dt><dd>{rupees(reco.requested_amount)}</dd></div>
            <div><dt>Estimated EMI</dt><dd>{rupees(reco.estimated_emi)} / month</dd></div>
            <div><dt>EMIs vs income</dt><dd>{percent((reco.emi_share_of_income || 0) * 100)}</dd></div>
            <div><dt>Largest affordable loan</dt><dd>{rupees(reco.suggested_max_amount)}</dd></div>
          </dl>
          <p className="fine">{reco.assumptions}</p>
        </div>
        <Ring value={score100} tone={tone} label="Risk score" />
      </div>

      <div className="grid grid-wide">
        <div className="card">
          <div className="big-kpis">
            <div>
              <div className="lab">Risk score</div>
              <div className="val">{score100} <small>/ 100</small></div>
              <div className={`meter ${tone}`}><div style={{ width: `${score100}%` }} /></div>
            </div>
            <div>
              <div className="lab">Default probability</div>
              <div className="val">{percent(result.probability_of_default, 0)}</div>
              <div className="meter red"><div style={{ width: `${result.probability_of_default}%` }} /></div>
            </div>
          </div>
          <p className="fine" style={{ marginTop: 22 }}>
            Higher risk score means safer. Scorecard scale: <b>{result.credit_score}</b> / {result.score_max} · model: {result.model?.name}
          </p>
        </div>

        <div className="card">
          <div className="card-head row">
            <h3 className="card-title">Applicant snapshot</h3>
            <Badge tone={verified ? "green" : "amber"}>{verified ? "Verified profile" : "Checks pending"}</Badge>
          </div>
          <div className="snapshot">
            <div><div className="snap-label">Credit score (CIBIL)</div><div className="snap-value">{applicant?.cibil_score ?? "—"}</div></div>
            <div><div className="snap-label">Monthly income</div><div className="snap-value">{rupees(applicant?.monthly_income)}</div></div>
            <div><div className="snap-label">Debt-to-income</div><div className="snap-value">{applicant?.dti_ratio != null ? `${(applicant.dti_ratio * 100).toFixed(1)}%` : "—"}</div></div>
            <div><div className="snap-label">Loan amount</div><div className="snap-value">{rupees(applicant?.new_loan_amount)}</div></div>
            <div><div className="snap-label">Previous defaults</div><div className="snap-value">{applicant?.defaults ?? "—"}</div></div>
          </div>
        </div>
      </div>

      {explainPath && (
        <div className="banner">
          <span className="b-ico"><Icon name="sparkles" size={22} /></span>
          <div className="b-body">
            <strong>Want to understand the decision?</strong>
            <p>Explore the factors behind this prediction.</p>
          </div>
          <Link to={explainPath} className="btn btn-dark">View explanation <Icon name="arrow" size={16} /></Link>
        </div>
      )}
    </div>
  );
}

export default PredictionView;
