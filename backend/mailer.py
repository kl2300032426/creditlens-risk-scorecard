"""E-mail the stored assessment to the customer (plain text + HTML)."""

from __future__ import annotations

import smtplib
from email.message import EmailMessage
from html import escape


class MailNotConfigured(RuntimeError):
    pass


def _text(name: str, result: dict) -> str:
    lines = [
        f"Dear {name},", "",
        "Your credit risk assessment with CreditLens is ready.", "",
        f"Recommendation: {result['recommendation']['label']} - {result['recommendation']['headline']}",
        f"Model decision: {result['decision']}",
        f"Risk level:    {result['risk_band']} ({result['risk_label']})",
        f"Score:         {result['credit_score']} (scale {result['score_min']}-{result['score_max']})",
        f"Chance of good credit: {result['good_credit_probability']}%", "",
        "WHY THIS RESULT", "-" * 40,
    ]
    for i, item in enumerate(result.get("explanation", []), 1):
        mark = "+" if item["direction"] == "reduces_risk" else "-"
        lines.append(f"{i}. [{mark}] {item['feature']}: {item['reason']}")
    lines += ["", "HOW TO IMPROVE", "-" * 40]
    lines += [f"{i}. {a}" for i, a in enumerate(result.get("improvement_advice", []), 1)]
    what_if = result.get("what_if") or []
    if what_if:
        lines += ["", "WHAT COULD CHANGE YOUR SCORE", "-" * 40]
        lines += [f"* {w['change']}: about +{w['score_gain']} points (to {w['new_score']})" for w in what_if]
    lines += ["", result.get("disclaimer", ""), "", "Regards,", "CreditLens"]
    return "\n".join(lines)


def _html(name: str, result: dict) -> str:
    good = result["decision"] == "GOOD CREDIT"
    colour = "#16a34a" if good else "#dc2626"

    def li(items):
        return "".join(f"<li style='margin:6px 0'>{escape(i)}</li>" for i in items)

    factors = "".join(
        f"<li style='margin:8px 0'><strong>{escape(f['feature'])}</strong> "
        f"<span style='color:{'#16a34a' if f['direction'] == 'reduces_risk' else '#dc2626'}'>"
        f"({'helps' if f['direction'] == 'reduces_risk' else 'hurts'})</span><br>"
        f"{escape(f['reason'])}</li>"
        for f in result.get("explanation", [])
    )
    what_if = "".join(
        f"<li style='margin:6px 0'>{escape(w['change'])}: about <strong>+{w['score_gain']}</strong> points</li>"
        for w in result.get("what_if", [])
    )
    return f"""\
<div style="font-family:Arial,sans-serif;max-width:620px;margin:auto;color:#0f172a">
  <h2 style="color:#0f2557">CreditLens <span style="color:#2563eb">AI</span></h2>
  <p>Dear {escape(name)}, your credit risk assessment is ready.</p>
  <div style="border:1px solid #e2e8f0;border-radius:12px;padding:18px;margin:16px 0">
    <div style="font-size:13px;color:#64748b">Recommendation</div>
    <div style="font-size:22px;font-weight:bold;color:{colour}">{escape(result['recommendation']['label'])}</div>
    <div style="color:#475569">{escape(result['recommendation']['headline'])}</div>
    <div style="margin-top:10px">Score: <strong>{result['credit_score']}</strong>
      (scale {result['score_min']}-{result['score_max']}) &middot; Risk level: <strong>{escape(result['risk_band'])}</strong></div>
    <div>Chance of good credit: <strong>{result['good_credit_probability']}%</strong></div>
  </div>
  <h3>Why this result</h3><ul style="padding-left:18px">{factors}</ul>
  <h3>How to improve</h3><ul style="padding-left:18px">{li(result.get('improvement_advice', []))}</ul>
  {"<h3>What could change your score</h3><ul style='padding-left:18px'>" + what_if + "</ul>" if what_if else ""}
  <p style="font-size:12px;color:#64748b;margin-top:24px">{escape(result.get('disclaimer', ''))}</p>
</div>"""


def send_assessment_email(cfg, to_name: str, to_email: str, result: dict) -> None:
    if not cfg["MAIL_USERNAME"] or not cfg["MAIL_PASSWORD"]:
        raise MailNotConfigured("E-mail is not set up on the server.")

    msg = EmailMessage()
    msg["Subject"] = "CreditLens – Your credit risk assessment"
    msg["From"] = cfg["MAIL_USERNAME"]
    msg["To"] = to_email
    msg.set_content(_text(to_name, result))
    msg.add_alternative(_html(to_name, result), subtype="html")

    with smtplib.SMTP(cfg["MAIL_HOST"], cfg["MAIL_PORT"], timeout=15) as server:
        server.starttls()
        server.login(cfg["MAIL_USERNAME"], cfg["MAIL_PASSWORD"])
        server.send_message(msg)
