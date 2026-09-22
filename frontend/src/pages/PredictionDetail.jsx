import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { apiJson } from "../api";
import AppShell from "../components/AppShell";
import Icon from "../components/Icon";
import PredictionView from "../components/PredictionView";
import { Alert, PageHead, Spinner } from "../components/ui";
import { useApi } from "../lib/hooks";
import { assessmentCode, dateTime } from "../lib/format";

function PredictionDetail() {
  const { id } = useParams();
  const { data, error, loading } = useApi(`/api/assessments/${id}`);
  const [mail, setMail] = useState({ state: "idle", message: "" });
  const a = data?.assessment;

  const send = async () => {
    setMail({ state: "sending", message: "" });
    try {
      const res = await apiJson(`/api/assessments/${id}/email`, { method: "POST" });
      setMail({ state: "ok", message: res.message });
    } catch (err) {
      setMail({ state: "error", message: err.message });
    }
  };

  return (
    <AppShell role="employee" section="Predictions">
      <PageHead eyebrow={`Assessment ${assessmentCode(id)}`} title="Credit risk assessment result"
        subtitle="Prediction generated from the submitted applicant profile."
        actions={<>
          <button className="btn btn-secondary" onClick={send} disabled={!a || mail.state === "sending"}>
            {mail.state === "sending" ? <><Spinner dark /> Sending…</> : <><Icon name="mail" size={16} /> {a?.email_sent_at ? "E-mail again" : "E-mail to customer"}</>}
          </button>
          <Link className="btn btn-secondary" to="/employee-assess">New assessment</Link>
        </>} />

      {loading && <div className="loading-block"><Spinner dark /></div>}
      {error && <Alert tone="error">{error}</Alert>}
      {a && (
        <div className="stack">
          {mail.state === "ok" && <Alert tone="success">{mail.message}</Alert>}
          {mail.state === "error" && <Alert tone="error">{mail.message}</Alert>}
          <p className="hint">{a.customer_name} · {a.customer_email} · assessed {dateTime(a.created_at)} · model {a.model_name} {a.model_version}</p>
          <PredictionView result={a.result} applicant={a} explainPath={`/employee-explainability/${id}`} />
        </div>
      )}
    </AppShell>
  );
}

export default PredictionDetail;
