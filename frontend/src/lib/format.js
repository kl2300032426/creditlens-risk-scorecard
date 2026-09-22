const rupeeFormat = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });

export const rupees = (n) => (n === null || n === undefined ? "—" : rupeeFormat.format(n));
export const percent = (n, digits = 0) => (n === null || n === undefined ? "—" : `${Number(n).toFixed(digits)}%`);
export const compact = (n) => new Intl.NumberFormat("en-IN", { notation: "compact", maximumFractionDigits: 1 }).format(n);

export function dateTime(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? "—"
    : d.toLocaleString("en-IN", { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" });
}

export const shortDay = (iso) => new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short" });

export function greeting(now = new Date()) {
  const h = now.getHours();
  return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}

export const assessmentCode = (id) => `CL-${10000 + Number(id)}`;

// action code from the API -> labels and colour
export const RECOMMENDATION = {
  approve: { label: "Approve", title: "Approval recommended", tone: "green" },
  approve_reduced: { label: "Approve lower amount", title: "Approval recommended for a lower amount", tone: "blue" },
  review: { label: "Manual review", title: "Manual review recommended", tone: "amber" },
  decline: { label: "Decline", title: "Decline recommended", tone: "red" },
};
export const recommendationInfo = (action) => RECOMMENDATION[action] || { label: action || "—", title: action || "—", tone: "gray" };

export function bandTone(band) {
  if (band === "Very Low" || band === "Low") return "green";
  if (band === "Medium") return "amber";
  return "red";
}
export const riskLabel = (band) => `${band} risk`;

export const initials = (name = "") =>
  name.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0].toUpperCase()).join("") || "U";

export function shortDateTime(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "—" : d.toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
}
