import { useState } from "react";
import { Alert, Spinner } from "./ui";
import { SAMPLES, SECTIONS, emptyForm, fromSample, toPayload, validate } from "../lib/fields";

function Field({ field, value, error, onChange }) {
  const id = `f-${field.name}`;
  const common = {
    id, name: field.name, value, "aria-invalid": Boolean(error),
    "aria-describedby": error ? `${id}-err` : field.hint ? `${id}-hint` : undefined,
    onChange: (e) => onChange(field.name, e.target.value),
  };
  return (
    <div className="field">
      <label htmlFor={id}>{field.label}{field.optional && <span className="opt">(optional)</span>}</label>
      {field.type === "select" ? (
        <select className={`select${error ? " invalid" : ""}`} {...common}>
          {field.options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
      ) : (
        <input className={`input${error ? " invalid" : ""}`} {...common}
          type={field.type} placeholder={field.placeholder}
          {...(field.type === "number" ? { min: field.min, max: field.max, step: field.step, inputMode: "decimal" } : {})} />
      )}
      {error ? <span className="error-text" id={`${id}-err`}>{error}</span>
        : field.hint && <span className="hint" id={`${id}-hint`}>{field.hint}</span>}
    </div>
  );
}

function AssessmentForm({ employee, values, setValues, onSubmit, loading, error, errorList }) {
  const [errors, setErrors] = useState({});
  const hasFieldErrors = Object.keys(errors).some((k) => errors[k]);

  const change = (name, value) => {
    setValues((v) => ({ ...v, [name]: value }));
    if (errors[name]) setErrors((e) => ({ ...e, [name]: undefined }));
  };

  const submit = (e) => {
    e.preventDefault();
    const found = validate(values, employee);
    setErrors(found);
    const first = Object.keys(found)[0];
    if (first) {
      const el = document.getElementById(`f-${first}`);
      el?.scrollIntoView({ behavior: "smooth", block: "center" });
      el?.focus({ preventScroll: true });
      return;
    }
    onSubmit(toPayload(values, employee));
  };

  return (
    <form onSubmit={submit} noValidate className="stack">
      <div className="sample-buttons">
        <span>Load an example:</span>
        {Object.entries(SAMPLES).map(([label, sample]) => (
          <button type="button" key={label} className="btn btn-secondary btn-sm"
            onClick={() => { setValues(fromSample(sample, employee)); setErrors({}); }}>
            {label}
          </button>
        ))}
        <button type="button" className="btn btn-link" onClick={() => { setValues(emptyForm(employee)); setErrors({}); }}>
          Clear
        </button>
      </div>

      {SECTIONS.filter((s) => employee || !s.employeeOnly).map((section) => (
        <fieldset key={section.id} className="card" style={{ border: "1px solid var(--line)" }}>
          <div className="card-head">
            <h2 className="card-title">{section.title}</h2>
            <p className="card-sub">{section.description}</p>
          </div>
          {section.fields && (
            <div className="form-grid">
              {section.fields.map((f) => (
                <Field key={f.name} field={f} value={values[f.name] ?? ""} error={errors[f.name]} onChange={change} />
              ))}
            </div>
          )}
          {section.switches && (
            <div className="switch-grid">
              {section.switches.map((s) => (
                <label className="switch-row" key={s.name}>
                  {s.label}
                  <span className="switch">
                    <input type="checkbox" role="switch" checked={Boolean(values[s.name])}
                      onChange={(e) => change(s.name, e.target.checked)} />
                    <span />
                  </span>
                </label>
              ))}
            </div>
          )}
        </fieldset>
      ))}

      {(error || hasFieldErrors) && (
        <Alert tone="error" title={hasFieldErrors ? "Please fix the highlighted fields." : error}
          items={hasFieldErrors ? undefined : errorList} />
      )}

      <div className="form-actions">
        <span className="hint">All amounts are in Indian rupees. Nothing is sent until you press the button.</span>
        <button className="btn btn-primary btn-lg" type="submit" disabled={loading}>
          {loading ? <><Spinner /> Assessing…</> : employee ? "Assess and save" : "Check my credit risk"}
        </button>
      </div>
    </form>
  );
}

export default AssessmentForm;
