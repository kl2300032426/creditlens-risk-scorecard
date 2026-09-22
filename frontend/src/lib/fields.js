// Form layout, validation rules and demo data. The ranges match backend/schemas.py.

const OPTIONS = {
  employment_type: [
    ["salaried", "Salaried"], ["self_employed", "Self-employed"],
    ["business", "Business owner"], ["contract", "Contract"],
  ],
  loan_purpose: [
    ["home", "Home"], ["vehicle", "Vehicle"], ["education", "Education"], ["personal", "Personal"],
    ["business", "Business"], ["consumer", "Consumer durable"], ["home_improvement", "Home improvement"],
    ["medical", "Medical"],
  ],
  sex: [["", "Prefer not to say"], ["female", "Female"], ["male", "Male"], ["other", "Other"]],
};

export const SECTIONS = [
  {
    id: "customer", employeeOnly: true, title: "Customer",
    description: "Who is this assessment for? The result can be e-mailed to this address.",
    fields: [
      { name: "customerName", label: "Full name", type: "text", placeholder: "e.g. Asha Rao", required: true },
      { name: "customerEmail", label: "E-mail", type: "email", placeholder: "name@example.com", required: true },
    ],
  },
  {
    id: "applicant", title: "Applicant and income",
    description: "Basic details and how the applicant earns.",
    fields: [
      { name: "age", label: "Age", type: "number", min: 18, max: 100, step: 1, int: true, hint: "Years" },
      { name: "sex", label: "Sex", type: "select", options: OPTIONS.sex, optional: true,
        hint: "Optional. Used only for the fairness audit, never for scoring." },
      { name: "employment_type", label: "Employment type", type: "select", options: OPTIONS.employment_type },
      { name: "employment_years", label: "Years in current work", type: "number", min: 0, max: 60, step: 0.1 },
      { name: "monthly_income", label: "Monthly income (₹)", type: "number", min: 1000, max: 10000000, step: 100 },
    ],
  },
  {
    id: "history", title: "Credit history",
    description: "What the credit bureau and past loans show.",
    fields: [
      { name: "cibil_score", label: "CIBIL score", type: "number", min: 300, max: 900, step: 1, int: true, hint: "300 to 900" },
      { name: "past_loans", label: "Past loans", type: "number", min: 0, max: 100, step: 1, int: true },
      { name: "on_time_payments", label: "On-time payments", type: "number", min: 0, max: 2000, step: 1, int: true },
      { name: "late_payments", label: "Late payments", type: "number", min: 0, max: 2000, step: 1, int: true },
      { name: "defaults", label: "Defaults", type: "number", min: 0, max: 100, step: 1, int: true },
    ],
  },
  {
    id: "obligations", title: "Current obligations",
    description: "Debt the applicant already carries.",
    fields: [
      { name: "existing_loans", label: "Active loans", type: "number", min: 0, max: 50, step: 1, int: true },
      { name: "existing_emi", label: "Total monthly EMI (₹)", type: "number", min: 0, max: 10000000, step: 100 },
      { name: "credit_utilization", label: "Credit utilization", type: "number", min: 0, max: 2, step: 0.01, hint: "0.30 means 30% of the limit" },
      { name: "dti_ratio", label: "Debt-to-income ratio", type: "number", min: 0, max: 5, step: 0.01, hint: "0.35 means 35% of income" },
    ],
  },
  {
    id: "assets", title: "Savings and balances",
    description: "Money the applicant holds today.",
    fields: [
      { name: "bank_balance", label: "Bank balance (₹)", type: "number", min: 0, max: 1000000000, step: 1000 },
      { name: "savings_balance", label: "Savings (₹)", type: "number", min: 0, max: 1000000000, step: 1000 },
    ],
  },
  {
    id: "loan", title: "Loan request",
    description: "What the applicant is asking for.",
    fields: [
      { name: "new_loan_amount", label: "Loan amount (₹)", type: "number", min: 1000, max: 1000000000, step: 1000 },
      { name: "loan_duration_months", label: "Duration (months)", type: "number", min: 1, max: 600, step: 1, int: true },
      { name: "loan_purpose", label: "Purpose", type: "select", options: OPTIONS.loan_purpose },
    ],
  },
  {
    id: "checks", title: "Verification and security",
    description: "Which checks are complete, and whether collateral is offered.",
    switches: [
      { name: "identity_verified", label: "Identity verified" },
      { name: "address_verified", label: "Address verified" },
      { name: "employment_verified", label: "Employment verified" },
      { name: "background_verified", label: "Background verified" },
      { name: "collateral_available", label: "Collateral offered" },
    ],
  },
];

export const NUMERIC_FIELDS = SECTIONS.flatMap((s) => (s.fields || []).filter((f) => f.type === "number"));
export const SWITCHES = SECTIONS.flatMap((s) => s.switches || []);

export const SAMPLES = {
  "Strong applicant": {
    "customerName": "Asha Rao",
    "customerEmail": "asha.rao@example.com",
    "age": 34,
    "sex": "female",
    "employment_type": "salaried",
    "employment_years": 8,
    "monthly_income": 78000,
    "cibil_score": 700,
    "past_loans": 4,
    "on_time_payments": 70,
    "late_payments": 2,
    "defaults": 0,
    "existing_loans": 1,
    "existing_emi": 11000,
    "credit_utilization": 0.27,
    "dti_ratio": 0.24,
    "bank_balance": 300000,
    "savings_balance": 160000,
    "new_loan_amount": 320000,
    "loan_duration_months": 36,
    "loan_purpose": "home",
    "identity_verified": 1,
    "address_verified": 1,
    "employment_verified": 1,
    "background_verified": 1,
    "collateral_available": 1
  },
  "Borderline applicant": {
    "customerName": "Priya Nair",
    "customerEmail": "priya.nair@example.com",
    "age": 41,
    "sex": "female",
    "employment_type": "self_employed",
    "employment_years": 6,
    "monthly_income": 72000,
    "cibil_score": 706,
    "past_loans": 3,
    "on_time_payments": 48,
    "late_payments": 3,
    "defaults": 0,
    "existing_loans": 2,
    "existing_emi": 16000,
    "credit_utilization": 0.42,
    "dti_ratio": 0.38,
    "bank_balance": 180000,
    "savings_balance": 90000,
    "new_loan_amount": 450000,
    "loan_duration_months": 48,
    "loan_purpose": "vehicle",
    "identity_verified": 1,
    "address_verified": 1,
    "employment_verified": 1,
    "background_verified": 1,
    "collateral_available": 0
  },
  "High-risk applicant": {
    "customerName": "Karan Mehta",
    "customerEmail": "karan.mehta@example.com",
    "age": 29,
    "sex": "male",
    "employment_type": "contract",
    "employment_years": 1.5,
    "monthly_income": 34000,
    "cibil_score": 602,
    "past_loans": 2,
    "on_time_payments": 14,
    "late_payments": 9,
    "defaults": 1,
    "existing_loans": 3,
    "existing_emi": 15000,
    "credit_utilization": 0.82,
    "dti_ratio": 0.62,
    "bank_balance": 22000,
    "savings_balance": 8000,
    "new_loan_amount": 600000,
    "loan_duration_months": 36,
    "loan_purpose": "personal",
    "identity_verified": 1,
    "address_verified": 1,
    "employment_verified": 0,
    "background_verified": 1,
    "collateral_available": 0
  }
};

export function emptyForm(employee) {
  const values = {
    customerName: "", customerEmail: "", sex: "", employment_type: "salaried", loan_purpose: "home",
  };
  NUMERIC_FIELDS.forEach((f) => { values[f.name] = ""; });
  SWITCHES.forEach((f) => { values[f.name] = true; });
  values.collateral_available = false;
  return employee ? values : { ...values, customerName: undefined, customerEmail: undefined };
}

export function fromSample(sample, employee) {
  const values = emptyForm(employee);
  Object.keys(values).forEach((k) => {
    if (sample[k] !== undefined) values[k] = typeof sample[k] === "number" && SWITCHES.some((s) => s.name === k) ? sample[k] === 1 : sample[k];
  });
  values.sex = sample.sex || "";
  return values;
}

// Returns { fieldName: "message" }. Empty object means the form is valid.
export function validate(values, employee) {
  const errors = {};
  if (employee) {
    if (!values.customerName || values.customerName.trim().length < 2) errors.customerName = "Enter the customer's name.";
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(values.customerEmail || "")) errors.customerEmail = "Enter a valid e-mail address.";
  }
  NUMERIC_FIELDS.forEach((f) => {
    const raw = values[f.name];
    if (raw === "" || raw === null || raw === undefined) { errors[f.name] = "Required."; return; }
    const n = Number(raw);
    if (!Number.isFinite(n)) errors[f.name] = "Enter a number.";
    else if (f.int && !Number.isInteger(n)) errors[f.name] = "Use a whole number.";
    else if (n < f.min || n > f.max) errors[f.name] = `Must be between ${f.min.toLocaleString("en-IN")} and ${f.max.toLocaleString("en-IN")}.`;
  });
  if (!errors.age && !errors.employment_years && Number(values.employment_years) > Number(values.age)) {
    errors.employment_years = "Cannot be more than age.";
  }
  if (!errors.past_loans && Number(values.past_loans) === 0 &&
      Number(values.on_time_payments) + Number(values.late_payments) > 0) {
    errors.past_loans = "Payment history exists, so past loans cannot be 0.";
  }
  return errors;
}

export function toPayload(values, employee) {
  const body = {};
  NUMERIC_FIELDS.forEach((f) => { body[f.name] = Number(values[f.name]); });
  SWITCHES.forEach((f) => { body[f.name] = values[f.name] ? 1 : 0; });
  body.employment_type = values.employment_type;
  body.loan_purpose = values.loan_purpose;
  if (values.sex) body.sex = values.sex;
  if (employee) {
    body.customerName = values.customerName.trim();
    body.customerEmail = values.customerEmail.trim();
  }
  return body;
}
