#!/usr/bin/env python3
"""
Browser end-to-end test: a teacher and a student in two headless Chromium windows
(local development only).

Needs the dev server running with dev users enabled in api/config.php (the default dev
user is the teacher and must be in api/admins.php), the seed data
(simulation 1 = the AF case, passphrase "beds2bytes") and Playwright:
    pip install playwright && playwright install chromium
    python3 v2/dev/e2e_test.py [app_url]        default http://localhost:3000/~bistromd/b2b/

Starts a new run of simulation 1 first. Each run uses a new student (e2e_<timestamp>),
who stays in the users table afterwards. Takes about a minute.

In the dev container Chromium lacks system libraries; they were unpacked without root
(apt-get download + dpkg -x) and passed in with LD_LIBRARY_PATH and FONTCONFIG_FILE.
"""
import re, sys, time
from playwright.sync_api import sync_playwright, expect

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:3000/~bistromd/b2b/").rstrip("/") + "/"
COOKIE_URL = re.match(r"https?://[^/]+/", BASE).group(0)
STUDENT = f"e2e_{int(time.time())}"
errors = []

def ctx_for(browser, user=None):
    """A browser window as `user`, or as the default dev user (the teacher) when None."""
    ctx = browser.new_context()
    if user:
        ctx.add_cookies([{"name": "b2b_dev_user", "value": user, "url": COOKIE_URL}])
    user = user or "teacher"
    page = ctx.new_page()
    page.on("console", lambda m: m.type == "error" and errors.append(f"[{user}] {m.text}"))
    page.on("pageerror", lambda e: errors.append(f"[{user}] {e}"))
    return page

def step(msg): print("·", msg, flush=True)

import urllib.request
urllib.request.urlopen(urllib.request.Request(BASE + "api/simulations/1/reset", method="POST"))

with sync_playwright() as p:
    b = p.chromium.launch()
    t = ctx_for(b)
    s = ctx_for(b, STUDENT)

    step("student: start page redirects to simulation list")
    s.goto(BASE)
    expect(s.locator("#whoami")).to_have_text(f"Logged in as {STUDENT}")
    row = s.locator(".row", has_text="AF – medical ward")
    expect(row).to_be_visible()
    expect(s.locator("#create-simulation-btn")).to_be_hidden()

    step("student: wrong then right passphrase")
    row.click()
    s.fill("#join-passphrase", "wrong"); s.click("#join-dialog button[value=join]")
    expect(s.locator("#join-error")).to_have_text("Wrong passphrase")
    s.fill("#join-passphrase", "beds2bytes"); s.click("#join-dialog button[value=join]")
    s.wait_for_url(re.compile(r"/dashboard/\?id=\d+"))
    sim_url = s.url

    step("teacher: opens dashboard, sees base values, can edit gauges")
    t.goto(sim_url)
    expect(t.locator("#hr-value")).to_have_value("128")
    expect(t.locator("#new-run-btn")).to_be_visible()
    expect(s.locator("#new-run-btn")).to_be_hidden()
    assert t.locator("#hr-value").evaluate("e => e.readOnly") is False
    assert s.locator("#hr-value").evaluate("e => e.readOnly") is True
    expect(s.locator("#journal")).to_have_value(re.compile("^NURSING DIAGNOSIS"))

    step("teacher: start from a clean run")
    t.once("dialog", lambda d: d.accept())
    t.click("#new-run-btn")
    expect(s.locator("#hr-value")).to_have_value("128", timeout=7000)

    step("teacher sets HR 150 -> student sees it within a poll")
    t.fill("#hr-value", "150"); t.press("#hr-value", "Enter"); t.locator("#hr-value").blur()
    t0 = time.time()
    expect(s.locator("#hr-value")).to_have_value("150", timeout=7000)
    print(f"   arrived after {time.time()-t0:.1f}s")

    step("student edits nurse journal")
    s.click("#journal")
    expect(s.locator("#journal")).not_to_have_attribute("readonly", "", timeout=3000)
    s.locator("#journal").press("Control+End")
    s.keyboard.type("\nStudent note 1")
    expect(s.locator("#journal-status")).to_have_text("Saved", timeout=5000)

    step("teacher sees the text and the lock")
    expect(t.locator("#journal")).to_have_value(re.compile("Student note 1$"), timeout=7000)
    expect(t.locator("#journal-status")).to_have_text(f"{STUDENT} is editing", timeout=10000)

    step("teacher clicks the locked journal: stays read-only")
    t.click("#journal")
    t.wait_for_timeout(800)
    assert t.locator("#journal").evaluate("e => e.readOnly") is True
    expect(t.locator("#journal-status")).to_have_text(f"{STUDENT} is editing")
    t.keyboard.type("SHOULD NOT APPEAR")
    t.locator("#journal").blur()

    step("student keeps lock across polls (12 s), then clicks away")
    s.wait_for_timeout(12000)
    s.keyboard.type(" still mine")
    expect(s.locator("#journal-status")).to_have_text("Saved", timeout=5000)
    s.click("h2")  # blur
    s.wait_for_timeout(500)

    step("teacher takes over the journal")
    t.click("#journal")
    expect(t.locator("#journal")).not_to_have_attribute("readonly", "", timeout=3000)
    val = t.locator("#journal").input_value()
    assert val.endswith("Student note 1 still mine") and "SHOULD NOT APPEAR" not in val, val
    t.locator("#journal").press("Control+End")
    t.click("#timestamp-btn")
    t.keyboard.type("teacher note")
    expect(t.locator("#journal-status")).to_have_text("Saved", timeout=5000)
    expect(s.locator("#journal")).to_have_value(re.compile(r"· \d\d:\d\d:\d\d - teacher note$"), timeout=7000)

    step("student clicks and types at once: nothing lost")
    s.select_option("#journal-dropdown", "ergo_notes")
    s.click("#journal"); s.keyboard.type("quick")
    expect(s.locator("#journal-status")).to_have_text("Saved", timeout=5000)
    expect(s.locator("#journal")).to_have_value("quick")
    s.click("h2")
    s.select_option("#journal-dropdown", "nurse_notes")

    step("student switches to physio journal: template")
    s.select_option("#journal-dropdown", "phys_notes")
    expect(s.locator("#journal")).to_have_value(re.compile("^OBSERVATION AND EXAMINATION"))

    step("teacher closes the tab while editing -> lock freed immediately")
    t.locator("#journal").press("Control+End"); t.keyboard.type(" bye")
    t.close(run_before_unload=True)
    s.select_option("#journal-dropdown", "nurse_notes")
    s.wait_for_timeout(1500)
    s.click("#journal")
    expect(s.locator("#journal")).not_to_have_attribute("readonly", "", timeout=3000)
    expect(s.locator("#journal")).to_have_value(re.compile("teacher note bye$"), timeout=7000)
    s.click("h2")

    step("new run resets student's view")
    t = ctx_for(b); t.goto(sim_url)
    expect(t.locator("#hr-value")).to_have_value("150")
    t.once("dialog", lambda d: d.accept())
    t.click("#new-run-btn")
    expect(t.locator("#hr-value")).to_have_value("128")
    expect(s.locator("#hr-value")).to_have_value("128", timeout=7000)
    expect(s.locator("#journal")).to_have_value(re.compile("^NURSING DIAGNOSIS.*Action Status$", re.S), timeout=7000)
    expect(s.locator("#journal-status")).to_have_text("A new run has started")
    expect(s.locator("#journal-status")).to_have_text("", timeout=10000)

    step("popups render case text")
    s.click("#report_icon")
    expect(s.locator("#popup-content")).to_contain_text("Creatinine 92 µmol/L")
    s.keyboard.press("Escape")
    s.click("#user_icon")
    expect(s.locator("#patient-name")).to_have_text("Erik Lindqvist (fictional)")
    s.keyboard.press("Escape")

    step("teacher: case and simulation management pages")
    t.goto(BASE + "simulations/")
    t.click("#create-simulation-btn")
    t.locator(".sim .edit").first.click()
    expect(t.locator("#case-name")).to_have_value("Atrial fibrillation with rapid ventricular response")
    expect(t.locator("#hr")).to_have_value("128")
    t.click("#case-form .cancel")
    t.locator(".sim .row-title").first.click()
    expect(t.locator("#case-information")).to_contain_text("Erik Lindqvist")
    t.fill("#sim-name", "E2E temp sim"); t.click("#simulation-submit")
    expect(t.locator("#message")).to_have_text("Simulation created")
    tmp = t.locator(".row", has_text="E2E temp sim")
    tmp.locator(".delete").click()
    t.click("#confirm-dialog button[value=ok]")
    expect(t.locator("#message")).to_have_text("Simulation deleted")
    expect(t.locator(".row", has_text="E2E temp sim")).to_have_count(0)

    b.close()

print("\nconsole errors:", errors or "none")
print("E2E PASSED")
