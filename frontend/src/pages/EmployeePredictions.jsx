import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import AppShell from "../components/AppShell";
import { Alert, Badge, PageHead, Spinner } from "../components/ui";
import { useApi } from "../lib/hooks";
import { assessmentCode, bandTone, dateTime, recommendationInfo, rupees } from "../lib/format";

const PAGE = 15;

function EmployeePredictions() {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const q = params.get("q") || "";
  const action = params.get("recommendation") || "";
  const offset = Number(params.get("offset") || 0);

  // keep the search box in step with the URL (the top-bar search also writes ?q=)
  const [text, setText] = useState(q);
  const [seenQ, setSeenQ] = useState(q);
  if (q !== seenQ) { setSeenQ(q); setText(q); }

  const update = (patch) => {
    const next = { ...Object.fromEntries(params), ...patch };
    Object.keys(next).forEach((k) => (next[k] === "" || next[k] === 0 || next[k] === undefined) && delete next[k]);
    setParams(next, { replace: true });
  };

  useEffect(() => {
    if (text.trim() === q) return undefined;
    const t = setTimeout(() => update({ q: text.trim(), offset: 0 }), 300);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text]);

  const { data, error, loading } = useApi(
    `/api/assessments?limit=${PAGE}&offset=${offset}&q=${encodeURIComponent(q)}&recommendation=${action}`);
  const rows = data?.assessments || [];
  const total = data?.total || 0;

  return (
    <AppShell role="employee" section="Predictions">
      <PageHead eyebrow="Saved predictions" title="Predictions"
        subtitle="Every assessment saved by your team. Select a row to open the full prediction." />
      <div className="card">
        <div className="toolbar">
          <input className="input" type="search" placeholder="Search by name or e-mail" value={text}
            onChange={(e) => setText(e.target.value)} aria-label="Search predictions" />
          <select className="select" value={action} aria-label="Filter by recommendation"
            onChange={(e) => update({ recommendation: e.target.value, offset: 0 })}>
            <option value="">All recommendations</option>
            <option value="approve">Approve</option>
            <option value="approve_reduced">Approve lower amount</option>
            <option value="review">Manual review</option>
            <option value="decline">Decline</option>
          </select>
        </div>

        {error && <Alert tone="error">{error}</Alert>}
        {loading && <div className="loading-block"><Spinner dark /></div>}
        {!loading && !error && rows.length === 0 && (
          <div className="empty"><h3>Nothing found</h3><p>{q || action ? "Try a different search or filter." : "Assessments you run will appear here."}</p></div>
        )}
        {!loading && rows.length > 0 && (
          <>
            <div className="table-wrap">
              <table className="table">
                <thead><tr>
                  <th>Reference</th><th>Customer</th><th className="num">Score</th><th>Risk</th>
                  <th>Recommendation</th><th className="num">Loan</th><th>Assessed by</th><th>Date</th>
                </tr></thead>
                <tbody>
                  {rows.map((r) => {
                    const info = recommendationInfo(r.recommendation);
                    return (
                      <tr key={r.id} className="clickable" tabIndex={0}
                        onClick={() => navigate(`/employee-predictions/${r.id}`)}
                        onKeyDown={(e) => e.key === "Enter" && navigate(`/employee-predictions/${r.id}`)}>
                        <td className="nowrap">{assessmentCode(r.id)}</td>
                        <td className="name">{r.customer_name}<span className="sub">{r.customer_email}</span></td>
                        <td className="num"><b style={{ color: "var(--ink)" }}>{r.risk_score}</b></td>
                        <td><Badge tone={bandTone(r.risk_band)}>{r.risk_band}</Badge></td>
                        <td><Badge tone={info.tone}>{info.label}</Badge></td>
                        <td className="num">{rupees(r.new_loan_amount)}</td>
                        <td>{r.assessed_by || "—"}</td>
                        <td className="nowrap">{dateTime(r.created_at)}{r.email_sent_at && <span className="sub">E-mailed</span>}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <div className="pager">
              <span>Showing {offset + 1}–{Math.min(offset + PAGE, total)} of {total}</span>
              <div>
                <button className="btn btn-secondary btn-sm" disabled={offset === 0} onClick={() => update({ offset: Math.max(0, offset - PAGE) })}>Previous</button>
                <button className="btn btn-secondary btn-sm" disabled={offset + PAGE >= total} onClick={() => update({ offset: offset + PAGE })}>Next</button>
              </div>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}

export default EmployeePredictions;
