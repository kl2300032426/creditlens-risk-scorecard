const COLORS = { green: "var(--green)", amber: "var(--amber)", red: "var(--red)", blue: "var(--blue-hi)" };

// Circular gauge, like a progress ring with the number in the middle.
function Ring({ value, max = 100, tone = "green", label, suffix = "/ 100", size }) {
  const r = 44;
  const c = 2 * Math.PI * r;
  const frac = Math.min(1, Math.max(0, value / max));
  return (
    <div className="ring" style={size ? { width: size, height: size } : undefined}
      role="img" aria-label={`${label}: ${value} ${suffix}`}>
      <svg viewBox="0 0 100 100">
        <circle className="track" cx="50" cy="50" r={r} fill="none" strokeWidth="7" />
        <circle cx="50" cy="50" r={r} fill="none" strokeWidth="7" strokeLinecap="round"
          stroke={COLORS[tone]} strokeDasharray={`${Math.max(frac * c, 1)} ${c}`} />
      </svg>
      <div className="center">
        <div className="num">{value}<small>{suffix}</small></div>
        <div className="lab">{label}</div>
      </div>
    </div>
  );
}

export default Ring;
