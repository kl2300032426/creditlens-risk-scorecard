import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { apiJson } from "../api";
import AppShell from "../components/AppShell";
import AssessmentForm from "../components/AssessmentForm";
import { PageHead } from "../components/ui";
import { emptyForm } from "../lib/fields";

function EmployeeAssess() {
  const navigate = useNavigate();
  const [values, setValues] = useState(() => emptyForm(true));
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState({ message: "", list: [] });

  const submit = async (payload) => {
    setLoading(true);
    setError({ message: "", list: [] });
    try {
      const data = await apiJson("/api/assessments", { method: "POST", body: JSON.stringify(payload) });
      navigate(`/employee-predictions/${data.id}`);
    } catch (err) {
      setError({ message: err.message, list: err.list });
      setLoading(false);
    }
  };

  return (
    <AppShell role="employee" section="Credit assessment">
      <PageHead eyebrow="New application" title="Credit assessment"
        subtitle="Enter the applicant's details. The prediction is saved to the history and opens on the next screen." />
      <AssessmentForm employee values={values} setValues={setValues} onSubmit={submit}
        loading={loading} error={error.message} errorList={error.list} />
    </AppShell>
  );
}

export default EmployeeAssess;
