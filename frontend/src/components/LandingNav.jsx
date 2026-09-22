import { Link } from "react-router-dom";
import Icon from "./Icon";
import ThemeToggle from "./ThemeToggle";

function LandingNav({ onStart }) {
  return (
    <nav className="l-nav" aria-label="Main">
      <Link to="/" className="l-brand" style={{ color: "inherit", textDecoration: "none" }}>
        <span className="mono">CR</span>
        <span><strong>CreditLens</strong><small>Responsible Lending Intelligence</small></span>
      </Link>
      <div className="l-links">
        <Link to="/approach">Our Approach</Link>
        <Link to="/approach/explainability">Explainability</Link>
        <Link to="/approach/fairness">Fairness</Link>
        <Link to="/approach/about">About</Link>
      </div>
      <div className="l-right">
        <ThemeToggle />
        {onStart
          ? <button className="btn btn-light" onClick={onStart}>Get Started <Icon name="arrow" size={16} /></button>
          : <Link className="btn btn-light" to="/">Get Started <Icon name="arrow" size={16} /></Link>}
      </div>
    </nav>
  );
}

export default LandingNav;
