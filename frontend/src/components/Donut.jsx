// Ring split into coloured arcs, with a number in the middle.
function Donut({ segments, centerValue, centerLabel }) {
  const r = 50, c = 2 * Math.PI * r;
  const total = segments.reduce((a, s) => a + s.value, 0);
  const gap = total > 0 && segments.filter((s) => s.value).length > 1 ? 9 : 0;
  let offset = 0;
  return (
    <div className="donut-wrap">
      <svg viewBox="0 0 140 140" width="230" height="230" role="img" aria-label="Risk distribution">
        <circle cx="70" cy="70" r={r} fill="none" stroke="var(--card-hi)" strokeWidth="15" />
        {total > 0 && segments.map((s) => {
          if (!s.value) return null;
          const len = Math.max(2, (s.value / total) * c - gap);
          const el = (
            <circle key={s.label} cx="70" cy="70" r={r} fill="none" stroke={s.color} strokeWidth="15" strokeLinecap="round"
              strokeDasharray={`${len} ${c}`} strokeDashoffset={-offset - gap / 2} transform="rotate(-90 70 70)" />
          );
          offset += (s.value / total) * c;
          return el;
        })}
        <text className="donut-center" x="70" y="72" textAnchor="middle">{centerValue}</text>
        <text className="donut-sub" x="70" y="90" textAnchor="middle">{centerLabel}</text>
      </svg>
    </div>
  );
}

export default Donut;
