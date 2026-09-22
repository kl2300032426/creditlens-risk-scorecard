import { useNavigate, useParams } from "react-router-dom";
import AppShell from "../components/AppShell";
import ExplainView from "../components/ExplainView";
import { Alert, PageHead, Spinner } from "../components/ui";
import { useApi } from "../lib/hooks";
import { assessmentCode } from "../lib/format";
import { Link } from "react-router-dom";

function Explainability() {
  const { id } = useParams();
  const navigate = useNavigate();
  const list = useApi("/api/assessments?limit=20");
  const rows = list.data?.assessments || [];
  const activeId = id || rows[0]?.id;
  const detail = useApi(activeId ? `/api/assessments/${activeId}` : null);
  const a = detail.data?.assessment;

  return (
    <AppShell role="employee" section="Explainability">
      <PageHead eyebrow="Transparent decisions" title="Why this prediction?"
        subtitle="The model should not only predict risk, but explain the factors influencing the decision."
        actions={rows.length > 0 && (
          <label className="picker">Applicant
            <select className="select" value={activeId || ""} onChange={(e) => navigate(`/employee-explainability/${e.target.value}`)}>
              {rows.map((r) => <option key={r.id} value={r.id}>{assessmentCode(r.id)} · {r.customer_name}</option>)}
            </select>
          </label>
        )} />

      {(list.loading || detail.loading) && <div className="loading-block"><Spinner dark /></div>}
      {(list.error || detail.error) && <Alert tone="error">{list.error || detail.error}</Alert>}
      {!list.loading && !list.error && rows.length === 0 && (
        <div className="empty"><h3>No predictions to explain yet</h3><p>Run an assessment first.</p>
          <Link className="btn btn-primary" to="/employee-assess">Start an assessment</Link></div>
      )}
      {a && <ExplainView result={a.result} code={assessmentCode(activeId)} />}
    </AppShell>
  );
}

export default Explainability;
