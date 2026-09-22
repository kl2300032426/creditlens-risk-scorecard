"""
End-to-end test in a real browser (Playwright + Chromium).

    pip install playwright && playwright install chromium
    cd backend && python manage.py seed-demo --assessments 60      # demo employee BANK1001 / Demo@12345
    EMPLOYEE_INVITE_CODE=BANK-2026 python app.py                   # backend on :5000
    cd ../frontend && npm run build && npm run preview             # frontend on :4173
    python scripts/e2e_smoke.py [screenshot_dir]

Covers the employee login (status light, wrong password, letter case, server down), the dashboard,
predictions, explainability, fairness, reports, settings, the customer self-check, light theme and a phone.
Fails if the browser logs any error.
"""
import sys
import uuid
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:4173/#"
INVITE = "BANK-2026"
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "screenshots")
OUT.mkdir(parents=True, exist_ok=True)
run = uuid.uuid4().hex[:6]
problems = []


def shot(page, name, full=True):
    page.wait_for_timeout(450)
    page.screenshot(path=str(OUT / f"{name}.png"), full_page=full)
    print("  screenshot", name)


def employee_login(page, employee_id, password):
    page.goto(f"{BASE}/employee-login")
    page.fill("#login-id", employee_id)
    page.fill("#login-password", password)
    page.click("button:has-text('Sign in')")


with sync_playwright() as p:
    browser = p.chromium.launch()
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    page.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text and problems.append(f"console: {m.text}"))
    page.on("pageerror", lambda e: problems.append(f"pageerror: {e}"))
    page.on("response", lambda r: r.status >= 500 and problems.append(f"HTTP {r.status} {r.url}"))

    print("1. landing")
    page.goto(f"{BASE}/")
    expect(page.get_by_role("heading", name="Credit Risk Scorecard")).to_be_visible()
    expect(page.get_by_text("Model accuracy (test)")).to_be_visible()
    shot(page, "01-landing", full=False)

    print("2. EMPLOYEE LOGIN")
    page.goto(f"{BASE}/employee-login")
    expect(page.get_by_text("Server connected")).to_be_visible()
    shot(page, "02-employee-login", full=False)

    print("   wrong password -> clear message")
    employee_login(page, "BANK1001", "not-the-password")
    expect(page.get_by_text("Invalid Employee ID or password.")).to_be_visible()
    shot(page, "03-login-wrong-password", full=False)

    print("   demo employee, typed in lower case")
    employee_login(page, "bank1001", "Demo@12345")
    page.wait_for_url("**/employee-dashboard")
    expect(page.get_by_text("Total applications")).to_be_visible()
    shot(page, "04-dashboard")

    print("   session survives a reload")
    page.reload()
    expect(page.get_by_text("Total applications")).to_be_visible()

    print("3. new employee registers and logs in")
    page.click("button[aria-label='Log out']")
    page.goto(f"{BASE}/employee-signup")
    page.fill("#su-name", "Meera Krishnan"); page.fill("#su-email", f"meera{run}@bank.in")
    page.fill("#su-phone", "9876543210"); page.fill("#su-employee_id", f"EMP{run}")
    page.fill("#su-invite_code", INVITE); page.fill("#su-username", f"meera{run}")
    page.fill("#su-password", "Str0ng-pass!")
    page.click("button:has-text('Create account')")
    page.wait_for_url("**/employee-login")
    employee_login(page, f"emp{run}", "Str0ng-pass!")          # different letter case than registered
    page.wait_for_url("**/employee-dashboard")

    print("4. credit assessment -> prediction -> explainability")
    page.click("a.sb-link:has-text('Credit assessment')")
    page.click("button:has-text('Assess and save')")
    expect(page.get_by_text("Please fix the highlighted fields.")).to_be_visible()
    shot(page, "05-validation", full=False)
    for i, label in enumerate(["Borderline applicant", "Strong applicant", "High-risk applicant"]):
        page.click(f"button:has-text('{label}')")
        page.fill("#f-customerEmail", f"cust{i}{run}@example.com")
        page.click("button:has-text('Assess and save')")
        expect(page.get_by_role("heading", name="Credit risk assessment result")).to_be_visible()
        shot(page, f"06-prediction-{i}-{label.split()[0].lower()}")
        if i == 0:
            page.click("a:has-text('View explanation')")
            expect(page.get_by_role("heading", name="Why this prediction?")).to_be_visible()
            expect(page.get_by_text("Key reason")).to_be_visible()
            shot(page, "07-explainability")
        page.click("a.sb-link:has-text('Credit assessment')")

    print("5. predictions list, search, filter")
    page.click("a.sb-link:has-text('Predictions')")
    expect(page.locator("table tbody tr").first).to_be_visible()
    page.fill("input[type=search]", f"cust1{run}")
    expect(page.locator("table tbody tr")).to_have_count(1)
    page.fill("input[type=search]", "")
    page.select_option("select[aria-label='Filter by recommendation']", "decline")
    page.wait_for_timeout(600)
    shot(page, "08-predictions", full=False)
    page.locator(".search input").fill(f"cust0{run}")
    page.locator(".search input").press("Enter")
    expect(page.locator("table tbody tr")).to_have_count(1)

    print("6. fairness, reports, csv")
    page.click("a.sb-link:has-text('Fairness')")
    expect(page.get_by_text("Hidden stand-in (proxy) test")).to_be_visible()
    shot(page, "09-fairness")
    page.click("a.sb-link:has-text('Reports')")
    expect(page.get_by_text("Model comparison")).to_be_visible()
    shot(page, "10-reports")
    with page.expect_download() as dl:
        page.click("button:has-text('Download assessments')")
    csv_text = Path(dl.value.path()).read_text()
    assert csv_text.startswith("reference,created_at_utc") and len(csv_text.splitlines()) > 60, "csv export looks wrong"

    print("7. notifications, theme, settings, password change")
    page.click("button[aria-label='Notifications']")
    expect(page.get_by_role("dialog", name="Notifications")).to_be_visible()
    shot(page, "11-notifications", full=False)
    page.keyboard.press("Escape")
    page.click("a.sb-link:has-text('Settings')")
    page.click("button:has-text('Light')")
    assert page.evaluate("document.documentElement.dataset.theme") == "light"
    shot(page, "12-settings-light")
    page.click("a.sb-link:has-text('Dashboard')")
    shot(page, "13-dashboard-light")
    page.click("button[aria-label='Switch to dark theme']")
    page.click("a.sb-link:has-text('Settings')")
    page.fill("#cp", "Str0ng-pass!"); page.fill("#np", "N3w-Passw0rd!"); page.fill("#cf", "N3w-Passw0rd!")
    page.click("button:has-text('Update password')")
    expect(page.get_by_text("Password updated.")).to_be_visible()
    page.click("button[aria-label='Log out']")
    employee_login(page, f"EMP{run}", "Str0ng-pass!")
    expect(page.get_by_text("Invalid Employee ID or password.")).to_be_visible()
    employee_login(page, f"EMP{run}", "N3w-Passw0rd!")
    page.wait_for_url("**/employee-dashboard")

    print("8. route guard and expired token")
    page.evaluate("localStorage.setItem('token', 'garbage')")
    page.goto(f"{BASE}/employee-predictions")
    page.wait_for_url("**/#/")
    page.goto(f"{BASE}/employee-fairness")
    expect(page.get_by_role("heading", name="Employee sign in")).to_be_visible()

    print("9. server down -> clear message")
    page.route("**/api/**", lambda route: route.abort())
    page.goto(f"{BASE}/employee-login")
    page.reload()
    expect(page.get_by_text("Server not reachable")).to_be_visible()
    expect(page.get_by_text("Cannot connect to the backend")).to_be_visible()
    shot(page, "14-server-down", full=False)
    page.unroute("**/api/**")

    print("10. customer flow")
    page.goto(f"{BASE}/customer-signup")
    page.fill("#su-name", "Ravi Shankar"); page.fill("#su-email", f"ravi{run}@example.com")
    page.fill("#su-phone", "9123456780"); page.fill("#su-username", f"ravi{run}")
    page.fill("#su-password", "Str0ng-pass!")
    page.click("button:has-text('Create account')")
    page.wait_for_url("**/customer-login")
    page.fill("#login-id", f"RAVI{run}"); page.fill("#login-password", "Str0ng-pass!")
    page.click("button:has-text('Sign in')")
    page.wait_for_url("**/customer-dashboard")
    shot(page, "15-customer-form", full=False)
    page.click("button:has-text('Borderline applicant')")
    page.click("button:has-text('Check my credit risk')")
    expect(page.get_by_text("Key reason")).to_be_visible()
    shot(page, "16-customer-result")
    page.goto(f"{BASE}/employee-dashboard")
    expect(page.get_by_role("heading", name="Customer sign in").or_(page.get_by_role("heading", name="Employee sign in"))).to_be_visible()

    print("11. phone")
    phone = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
    mp = phone.new_page()
    mp.on("pageerror", lambda e: problems.append(f"mobile pageerror: {e}"))
    mp.goto(f"{BASE}/")
    shot(mp, "17-mobile-landing", full=False)
    employee_login(mp, "BANK1001", "Demo@12345")
    mp.wait_for_url("**/employee-dashboard")
    expect(mp.get_by_text("Total applications")).to_be_visible()
    shot(mp, "18-mobile-dashboard", full=False)
    mp.click("button[aria-label='Toggle menu']")
    expect(mp.locator(".sidebar")).to_be_visible()
    shot(mp, "19-mobile-menu", full=False)
    mp.click("a.sb-link:has-text('Predictions')")
    expect(mp.locator("table tbody tr").first).to_be_visible()
    if mp.evaluate("document.documentElement.scrollWidth > window.innerWidth"):
        problems.append("mobile page scrolls sideways")
    browser.close()

if problems:
    print("\nPROBLEMS:")
    print("\n".join(f" - {x}" for x in problems))
    sys.exit(1)
print("\nAll browser checks passed, no console errors.")
