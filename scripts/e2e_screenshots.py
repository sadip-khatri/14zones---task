"""End-to-end smoke test + screenshot capture (Playwright, Chromium).

Prereqs: API on :8000 and web app on :5173, database seeded with SEED_DEMO_DATA=true.
    pip install playwright && playwright install chromium
    python scripts/e2e_screenshots.py
Screenshots are written to docs/screenshots/.
"""

import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

WEB = "http://localhost:5173"
OUT = Path(__file__).resolve().parent.parent / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)

problems: list[str] = []


def shot(page: Page, name: str, full: bool = True) -> None:
    page.wait_for_timeout(250)
    page.screenshot(path=str(OUT / f"{name}.png"), full_page=full)
    print("  📸", name)


def login(page: Page, email: str, password: str) -> None:
    page.goto(f"{WEB}/login")
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password").fill(password)
    page.get_by_role("button", name="Log in").click()
    page.wait_for_url(lambda url: not url.endswith("/login"))  # wait for the session to be established


def logout(page: Page) -> None:
    page.get_by_role("button", name="Log out").first.click()
    expect(page).to_have_url(f"{WEB}/login")


def local_slot(days: int, hour: int) -> str:
    return (datetime.now() + timedelta(days=days)).replace(hour=hour, minute=0, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M")


def main() -> int:
    stamp = int(time.time())
    email = f"e2e{stamp}@example.com"
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        # 4xx "Failed to load resource" lines are expected here (we deliberately trigger 401/409); 5xx are caught below.
        page.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text and problems.append(f"console: {m.text}"))
        page.on("pageerror", lambda e: problems.append(f"pageerror: {e}"))
        page.on("response", lambda r: r.status >= 500 and problems.append(f"HTTP {r.status} {r.url}"))

        print("1. Public catalogue")
        page.goto(f"{WEB}/services")
        expect(page.get_by_role("heading", name="Home Deep Cleaning")).to_be_visible()
        shot(page, "01-service-listing")
        page.get_by_label("Search").fill("plumb")
        expect(page.get_by_role("heading", name="Plumbing Repair")).to_be_visible()
        expect(page.get_by_role("heading", name="Home Deep Cleaning")).to_have_count(0)
        page.get_by_label("Search").fill("zzzz-nothing")
        expect(page.get_by_text("No services found")).to_be_visible()
        shot(page, "02-service-listing-empty-state", full=False)
        page.get_by_label("Search").fill("")
        page.get_by_role("heading", name="Standard Cleaning").click()
        expect(page.get_by_role("heading", name="Standard Cleaning", level=1)).to_be_visible()
        expect(page.get_by_role("button", name="Log in to book")).to_be_visible()
        shot(page, "03-service-details")

        print("2. Route protection")
        page.goto(f"{WEB}/bookings")
        expect(page).to_have_url(f"{WEB}/login")
        page.goto(f"{WEB}/admin")
        expect(page).to_have_url(f"{WEB}/login")

        print("3. Login validation + failure")
        page.goto(f"{WEB}/login")
        page.get_by_role("button", name="Log in").click()
        expect(page.get_by_text("Email is required")).to_be_visible()
        page.get_by_label("Email").fill("customer@example.com")
        page.get_by_label("Password").fill("wrong-password")
        page.get_by_role("button", name="Log in").click()
        expect(page.get_by_text("Incorrect email or password")).to_be_visible()
        shot(page, "04-login-error", full=False)

        print("4. Registration")
        page.goto(f"{WEB}/register")
        page.get_by_label("Full name").fill("E2E Tester")
        page.get_by_label("Email").fill(email)
        page.get_by_label("Password", exact=True).fill("weakpass")
        page.get_by_label("Confirm password").fill("different1")
        page.get_by_role("button", name="Sign up").click()
        expect(page.get_by_text("Include at least one letter and one number")).to_be_visible()
        expect(page.get_by_text("Passwords do not match")).to_be_visible()
        shot(page, "05-register-validation", full=False)
        page.get_by_label("Password", exact=True).fill("Testing123")
        page.get_by_label("Confirm password").fill("Testing123")
        page.get_by_label("Phone (optional)").fill("+977 9812345678")
        page.get_by_role("button", name="Sign up").click()
        expect(page).to_have_url(f"{WEB}/dashboard")
        expect(page.get_by_text("Hello, E2E")).to_be_visible()
        expect(page.get_by_text("Nothing scheduled yet")).to_be_visible()
        shot(page, "06-customer-dashboard-empty")

        print("5. Customer cannot open admin area")
        page.goto(f"{WEB}/admin")
        expect(page).to_have_url(f"{WEB}/dashboard")

        print("6. Create booking")
        page.goto(f"{WEB}/services")
        page.get_by_role("heading", name="Plumbing Repair").click()
        page.get_by_role("button", name="Book this service").click()
        expect(page.get_by_role("heading", name="Book a service")).to_be_visible()
        page.get_by_role("button", name="Confirm booking").click()
        expect(page.get_by_text("Choose a date and time")).to_be_visible()
        page.get_by_label("Date & time").fill(local_slot(-1, 10))
        page.get_by_role("button", name="Confirm booking").click()
        expect(page.get_by_text("at least 30 minutes from now")).to_be_visible()
        page.get_by_label("Date & time").fill(local_slot(3, 14))
        page.get_by_label("Service address (optional)").fill("Thamel, Kathmandu")
        page.get_by_label("Notes (optional)").fill("Kitchen tap is leaking.")
        shot(page, "07-booking-create")
        page.get_by_role("button", name="Confirm booking").click()
        expect(page).to_have_url(f"{WEB}/bookings")
        expect(page.get_by_text("Booking requested")).to_be_visible()
        row = page.get_by_role("row").filter(has_text="Plumbing Repair")
        expect(row.get_by_text("Pending")).to_be_visible()
        shot(page, "08-my-bookings")

        print("7. Slot capacity (Plumbing Repair allows 1 per slot) -> second customer blocked")
        page.goto(f"{WEB}/dashboard")
        expect(page.get_by_text("Upcoming bookings")).to_be_visible()
        shot(page, "09-customer-dashboard")
        logout(page)
        login(page, "sita@example.com", "Customer@123")
        expect(page).to_have_url(f"{WEB}/dashboard")
        page.goto(f"{WEB}/services")
        page.get_by_role("heading", name="Plumbing Repair").click()
        page.get_by_role("button", name="Book this service").click()
        page.get_by_label("Date & time").fill(local_slot(3, 14))
        page.get_by_label("Contact phone").fill("+977 9800000002")
        page.get_by_role("button", name="Confirm booking").click()
        expect(page.get_by_text("fully booked")).to_be_visible()
        shot(page, "10-slot-full-error", full=False)
        logout(page)

        print("8. Customer detail modal + cancel")
        login(page, email, "Testing123")
        page.goto(f"{WEB}/bookings")
        row = page.get_by_role("row").filter(has_text="Plumbing Repair")
        row.get_by_role("button", name="Details").click()
        expect(page.get_by_role("dialog").get_by_text("Kitchen tap is leaking.")).to_be_visible()
        shot(page, "11-booking-details", full=False)
        page.keyboard.press("Escape")
        row.get_by_role("button", name="Cancel").click()
        page.get_by_label("Reason (optional)").fill("Plumber came earlier")
        page.get_by_role("button", name="Yes, cancel it").click()
        expect(page.get_by_text("Booking cancelled")).to_be_visible()
        expect(row.get_by_text("Cancelled")).to_be_visible()
        expect(row.get_by_role("button", name="Cancel")).to_have_count(0)
        logout(page)

        print("9. Admin")
        login(page, "admin@example.com", "Admin@12345")
        expect(page).to_have_url(f"{WEB}/admin")
        expect(page.get_by_text("Bookings by status")).to_be_visible()
        shot(page, "12-admin-dashboard")

        page.goto(f"{WEB}/admin/services")
        expect(page.get_by_role("cell", name="Home Deep Cleaning")).to_be_visible()
        shot(page, "13-admin-services")
        page.get_by_role("button", name="+ New service").first.click()
        page.get_by_role("button", name="Create service").click()
        expect(page.get_by_text("Name must be at least 2 characters")).to_be_visible()
        page.get_by_label("Name").fill(f"E2E Window Cleaning {stamp}")
        page.get_by_label("Category").fill("Cleaning")
        page.get_by_label("Price ($)").fill("-5")
        page.get_by_role("button", name="Create service").click()
        expect(page.get_by_text("Price cannot be negative")).to_be_visible()
        shot(page, "14-admin-service-form-validation", full=False)
        page.get_by_label("Price ($)").fill("42.5")
        page.get_by_role("button", name="Create service").click()
        expect(page.get_by_text("Service created")).to_be_visible()
        new_row = page.get_by_role("row").filter(has_text=f"E2E Window Cleaning {stamp}")
        expect(new_row).to_be_visible()
        new_row.get_by_role("button", name="Pause").click()
        expect(new_row.get_by_text("Unavailable")).to_be_visible()
        page.on("dialog", lambda d: d.accept())
        new_row.get_by_role("button", name="Deactivate").click()
        expect(new_row.get_by_text("Deactivated")).to_be_visible()

        page.goto(f"{WEB}/admin/bookings")
        expect(page.get_by_role("cell", name="Sita Sharma").first).to_be_visible()
        shot(page, "15-admin-bookings")
        page.get_by_label("Status", exact=True).select_option("PENDING")
        page.wait_for_timeout(500)
        pending_row = page.get_by_role("row").filter(has_text="Home Deep Cleaning").first
        pending_row.get_by_role("button", name="Confirm").click()
        page.get_by_label("Note (optional)").fill("Confirmed by phone")
        shot(page, "16-admin-status-change", full=False)
        page.get_by_role("dialog").get_by_role("button", name="Confirm").click()
        expect(page.get_by_text("→ Confirmed")).to_be_visible()
        page.get_by_label("Status", exact=True).select_option("CONFIRMED")
        page.wait_for_timeout(500)
        row = page.get_by_role("row").filter(has_text="Home Deep Cleaning").first
        row.get_by_role("button", name="Details").click()
        expect(page.get_by_role("dialog").get_by_text("Confirmed by phone")).to_be_visible()
        shot(page, "17-admin-booking-history", full=False)
        page.keyboard.press("Escape")

        page.get_by_label("Status", exact=True).select_option("COMPLETED")
        page.wait_for_timeout(500)
        completed = page.get_by_role("row").filter(has_text="Haircut")
        expect(completed).to_be_visible()
        expect(completed.get_by_role("button", name="Cancel")).to_have_count(0)  # final state: no actions

        page.goto(f"{WEB}/admin/users")
        expect(page.get_by_role("cell", name=email)).to_be_visible()
        shot(page, "18-admin-users")
        logout(page)

        print("10. Mobile layout")
        mobile = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
        m = mobile.new_page()
        m.on("pageerror", lambda e: problems.append(f"pageerror(mobile): {e}"))
        m.goto(f"{WEB}/services")
        expect(m.get_by_role("heading", name="Services", level=1)).to_be_visible()
        shot(m, "19-mobile-services")
        m.get_by_label("Toggle menu").click()
        shot(m, "20-mobile-menu", full=False)
        overflow = m.evaluate("document.documentElement.scrollWidth > window.innerWidth")
        if overflow:
            problems.append("mobile: horizontal overflow on /services")
        browser.close()

    if problems:
        print("\n❌ PROBLEMS:")
        for p in dict.fromkeys(problems):
            print("  -", p)
        return 1
    print("\n✅ All end-to-end checks passed, no console errors.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
