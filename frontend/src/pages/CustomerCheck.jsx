import { useEffect, useState } from "react";
import { apiJson, getUser } from "../api";
import AppShell from "../components/AppShell";
import AssessmentForm from "../components/AssessmentForm";
import ExplainView from "../components/ExplainView";
import PredictionView from "../components/PredictionView";
import { Alert, PageHead } from "../components/ui";
import { emptyForm } from "../lib/fields";

function CustomerCheck() {
  const user = getUser() || {};
  const [values, setValues] = useState(() => emptyForm(false));
  const [state, setState] = useState({ result: null, applicant: null });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState({ message: "", list: [] });

  useEffect(() => { if (state.result) window.scrollTo({ top: 0, behavior: "smooth" }); }, [state.result]);

  const submit = async (payload) => {
    setLoading(true);
    setError({ message: "", list: [] });
    try {
      const data = await apiJson("/api/self-assessment", { method: "POST", body: JSON.stringify(payload) });
      setState({ result: data, applicant: payload });
    } catch (err) {
      setError({ message: err.message, list: err.list });
    } finally {
      setLoading(false);
    }
  };

  const { result, applicant } = state;
  return (
    <AppShell role="customer" section="Credit check">
      <PageHead eyebrow="Private self-check"
        title={result ? "Your credit check" : `Hello, ${(user.name || "there").split(" ")[0]}`}
        subtitle={result ? "Here is what the scorecard sees, and what could improve it."
          : "Enter your details to see your credit risk, the reasons behind it, and how to improve it."}
        actions={result && <button className="btn btn-secondary" onClick={() => setState({ result: null, applicant: null })}>Change my details</button>} />
      <div className="stack">
        <Alert tone="info">
          This is a private self-check. Your details are used to calculate the result and are <strong>not stored</strong>.
          It is an estimate, not a loan decision.
        </Alert>
        {result ? (
          <>
            <PredictionView result={result} applicant={applicant} />
            <ExplainView result={result} />
          </>
        ) : (
          <AssessmentForm employee={false} values={values} setValues={setValues} onSubmit={submit}
            loading={loading} error={error.message} errorList={error.list} />
        )}
      </div>
    </AppShell>
  );
}

export default CustomerCheck;
