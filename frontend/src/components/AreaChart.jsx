// Smooth line + soft fill. Labels under the line; at most `every`-th label is drawn.
function AreaChart({ data, height = 300, every = 1 }) {
  const W = 720, padX = 26, top = 16, bottom = 34;
  const H = height;
  const peak = Math.max(1, ...data.map((d) => d.count));
  const step = peak <= 5 ? 1 : peak <= 20 ? 5 : peak <= 50 ? 10 : Math.pow(10, Math.floor(Math.log10(peak)));
  const yMax = Math.max(step, Math.ceil(peak / step) * step);
  const x = (i) => padX + (data.length === 1 ? (W - 2 * padX) / 2 : (i * (W - 2 * padX)) / (data.length - 1));
  const y = (v) => top + (1 - v / yMax) * (H - top - bottom);
  const pts = data.map((d, i) => [x(i), y(d.count)]);

  // Catmull-Rom to Bezier for a smooth curve
  let line = pts.length ? `M ${pts[0][0]} ${pts[0][1]}` : "";
  for (let i = 0; i < pts.length - 1; i += 1) {
    const p0 = pts[i - 1] || pts[i], p1 = pts[i], p2 = pts[i + 1], p3 = pts[i + 2] || p2;
    const c1 = [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6];
    const c2 = [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6];
    line += ` C ${c1[0]} ${Math.min(c1[1], H - bottom)} ${c2[0]} ${Math.min(c2[1], H - bottom)} ${p2[0]} ${p2[1]}`;
  }
  const area = pts.length ? `${line} L ${pts[pts.length - 1][0]} ${H - bottom} L ${pts[0][0]} ${H - bottom} Z` : "";
  const ticks = [0, 1, 2, 3, 4].map((i) => (yMax * i) / 4);

  return (
    <div className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Applications over time">
        <defs>
          <linearGradient id="areaFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#3b82f6" stopOpacity="0.32" />
            <stop offset="100%" stopColor="#3b82f6" stopOpacity="0.02" />
          </linearGradient>
        </defs>
        {ticks.map((t) => (
          <g key={t}>
            <line className="gl" x1={padX} x2={W - padX} y1={y(t)} y2={y(t)} />
            <text className="ax" x={padX - 8} y={y(t) + 4} textAnchor="end" opacity="0">{t}</text>
          </g>
        ))}
        <path className="ar" d={area} />
        <path className="ln" d={line} />
        {data.length <= 12 && pts.map(([px, py], i) => (
          <circle key={data[i].label} className="pt" cx={px} cy={py} r="4"><title>{`${data[i].label}: ${data[i].count}`}</title></circle>
        ))}
        {data.map((d, i) => (i % every === 0 || i === data.length - 1) && (
          <text key={d.label + i} className="ax" x={x(i)} y={H - 10} textAnchor="middle">{d.label}</text>
        ))}
      </svg>
    </div>
  );
}

export default AreaChart;
