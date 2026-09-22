import { useEffect } from "react";
import { Link, useParams } from "react-router-dom";
import Icon from "../components/Icon";
import LandingNav from "../components/LandingNav";

const STEPS = [
  ["1", "Collect", "Income, employment, credit history, debts, savings, the loan request and verification status."],
  ["2", "Score", "A tuned model turns those details into a probability of default and a 300–900 score."],
  ["3", "Recommend", "Approve, approve a lower amount, send to manual review, or decline, with the largest affordable loan."],
  ["4", "Explain and audit", "Every result lists what helped and what hurt. Outcomes are audited across groups."],
];

function Approach() {
  const { topic } = useParams();
  useEffect(() => {
    document.getElementById(topic || "approach")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [topic]);

  return (
    <div className="landing">
      <LandingNav />
      <div className="l-features" style={{ paddingTop: 48, maxWidth: 980 }}>
        <section id="approach" className="stack" style={{ scrollMarginTop: 24 }}>
          <span className="eyebrow">Our approach</span>
          <h1 style={{ fontSize: 40, letterSpacing: "-0.03em" }}>Decisions that are accurate, transparent and fair.</h1>
          <p style={{ fontSize: 17, maxWidth: 720 }}>
            Banks receive many loan applications every day, so it matters to know whether a customer is likely to repay.
            CreditLens predicts that risk, gives the reason in plain language, and checks the model treats different groups fairly.
          </p>
          <div className="grid grid-4">
            {STEPS.map(([n, t, d]) => (
              <div className="card" key={n}>
                <span className="ico-tile" style={{ fontWeight: 800 }}>{n}</span>
                <h3 style={{ margin: "14px 0 6px", fontSize: 17 }}>{t}</h3>
                <p style={{ fontSize: 14 }}>{d}</p>
              </div>
            ))}
          </div>
        </section>

        <section id="explainability" className="card mt" style={{ scrollMarginTop: 24 }}>
          <span className="eyebrow">Explainability</span>
          <h2 style={{ fontSize: 26, margin: "8px 0 10px" }}>Every decision comes with reasons</h2>
          <p>
            The model is a logistic regression, chosen because it matches more complex models on this data and can be explained exactly.
            SHAP values show how much each factor pushed the score up or down. CreditLens turns them into sentences that use the
            applicant's own numbers, ranks the factors, and shows what one realistic change (such as lowering card use to 30%) would do.
          </p>
        </section>

        <section id="fairness" className="card mt" style={{ scrollMarginTop: 24 }}>
          <span className="eyebrow">Fairness</span>
          <h2 style={{ fontSize: 26, margin: "8px 0 10px" }}>Sex and age never enter the score</h2>
          <p>
            They are removed from the model. They are still used to audit results: approval rate, error rates and disparate impact are measured
            by sex and by age group, and a separate test checks whether the other inputs could act as a hidden stand-in.
            The results are on the Fairness page for employees.
          </p>
        </section>

        <section id="about" className="card mt" style={{ scrollMarginTop: 24 }}>
          <span className="eyebrow">About</span>
          <h2 style={{ fontSize: 26, margin: "8px 0 10px" }}>Engineering Capstone Project</h2>
          <p>
            Credit-Risk Scorecard with Explainability and Fairness · Domain: Data Science and Big Data Analytics · Sector: BFSI.
            Built with Python and Flask, PostgreSQL or SQLite, Apache Spark and scikit-learn, and React.
          </p>
          <div className="callout warn mt"><strong>Demonstration only. </strong>The data is synthetic. Do not use these results for real lending decisions.</div>
        </section>

        <p style={{ textAlign: "center", marginTop: 36 }}>
          <Link className="btn btn-primary btn-lg" to="/employee-login">Get started <Icon name="arrow" size={17} /></Link>
        </p>
      </div>
      <footer className="l-foot">CreditLens · Responsible Lending Intelligence</footer>
    </div>
  );
}

export default Approach;
