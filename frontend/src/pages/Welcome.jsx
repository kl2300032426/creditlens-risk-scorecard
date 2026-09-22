import { Link, useNavigate } from "react-router-dom";
import Icon from "../components/Icon";
import LandingNav from "../components/LandingNav";
import Ring from "../components/Ring";
import { useApi } from "../lib/hooks";

function Welcome() {
  const navigate = useNavigate();
  const { data: health } = useApi("/api/health");
  const scrollToPortals = () => document.getElementById("portals")?.scrollIntoView({ behavior: "smooth" });

  return (
    <div className="landing">
      <LandingNav onStart={scrollToPortals} />

      <section className="hero">
        <div>
          <span className="pill"><Icon name="sparkles" size={15} /> AI-powered credit intelligence</span>
          <h1>Credit Risk Scorecard <span>with Explainability and Fairness</span></h1>
          <p className="lead">
            CreditLens helps financial institutions assess credit risk with AI-powered predictions
            that are transparent, explainable and fair.
          </p>
          <div className="hero-cta">
            <button className="btn btn-light btn-lg" onClick={() => navigate("/employee-login")}>Assess Credit Risk <Icon name="arrow" size={17} /></button>
            <button className="btn btn-light btn-lg" onClick={() => navigate("/approach")}>Explore Platform</button>
          </div>
          <div className="hero-checks">
            <span><Icon name="check" size={16} /> Explainable by default</span>
            <span><Icon name="check" size={16} /> Fairness monitored</span>
            <span><Icon name="check" size={16} /> Data-driven decisions</span>
          </div>
        </div>

        <div className="hero-card" aria-label="Sample assessment">
          <div className="hc-top"><span>Sample assessment</span><span>Analysis complete</span></div>
          <div className="hc-applicant">
            <div><small>Applicant</small><strong>Sample applicant</strong></div>
            <span className="badge badge-green">● Low risk</span>
          </div>
          <div className="hc-mid">
            <Ring value={82} tone="green" label="Risk score" />
            <div className="hc-score">
              <small>Credit risk score</small><br />
              <b>82 <span>/ 100</span></b>
              <div className="meter green"><div style={{ width: "82%" }} /></div>
              <small style={{ display: "block", marginTop: 12 }}>Recommendation: <b style={{ fontSize: 14 }}>Approve</b></small>
            </div>
          </div>
          <div className="hc-bottom">
            <div><small>Default probability</small><b>18%</b></div>
            <div style={{ textAlign: "right" }}><small>Model accuracy (test)</small><b>{health ? `${(health.test_accuracy * 100).toFixed(1)}%` : "—"}</b></div>
          </div>
        </div>
      </section>

      <section className="l-features" id="portals">
        <div className="grid grid-2">
          <Link to="/employee-login" className="portal-card">
            <span className="ico-tile"><Icon name="briefcase" size={24} /></span>
            <h3>Employee portal</h3>
            <p>Assess applicants, review predictions, e-mail results and inspect model quality and fairness.</p>
            <span className="go">Sign in as employee →</span>
          </Link>
          <Link to="/customer-login" className="portal-card">
            <span className="ico-tile"><Icon name="user" size={24} /></span>
            <h3>Customer portal</h3>
            <p>Check your own credit risk, see what affects it and what could improve it. Nothing you enter is stored.</p>
            <span className="go">Sign in as customer →</span>
          </Link>
        </div>
        <div className="grid grid-3 mt">
          {[
            ["trend", "Predict risk", "Machine learning compared on income, loan amount, credit history and other financial details."],
            ["search", "Explain every result", "Each score comes with the factors behind it, written with the applicant's own numbers."],
            ["scale", "Check fairness", "Sex and age never enter the model. Outcomes are audited across groups."],
          ].map(([icon, title, text]) => (
            <div className="card" key={title}>
              <span className="ico-tile"><Icon name={icon} size={22} /></span>
              <h3 style={{ margin: "14px 0 6px", fontSize: 17 }}>{title}</h3>
              <p style={{ fontSize: 14.5 }}>{text}</p>
            </div>
          ))}
        </div>
      </section>
      <footer className="l-foot">Engineering Capstone Project · Department of Computer Science and Engineering · Synthetic data, for demonstration only</footer>
    </div>
  );
}

export default Welcome;
