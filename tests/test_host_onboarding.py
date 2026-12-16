"""Regression tests for the homepage host entry and the /host intake.

Run from the repo root:
    pip install pytest playwright && python -m playwright install chromium
    python -m pytest tests -q

Every request that leaves localhost is caught. Formspree is answered by a stub,
and any other external request fails the test. Nothing is sent to live Formspree.
Set KANPAI_BROWSER=chromium|firefox|webkit and KANPAI_CHROME=/path/to/chrome if needed.
"""
import functools
import http.server
import json
import os
import socketserver
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

import pytest
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FORMSPREE = "formspree.io"

# Fictional fixtures only.
HOST = {
    "name": "Rosa Test-Fixture",
    "email": "rosa.fixture@example.test",
    "community": "Café Salon — Rosa’s ‘Thursday’ night",
    "description": "Talks, dinner and a long table. Ünïcödé ok.",
    "headcount": "35",
    "location": "Mission, San Francisco",
    "audience": "Founders, researchers and writers",
    "wont_accept": "PRIVATE-BOUNDARY: no vape brands",
    "sponsor_fit": "PRIVATE-FIT: bookshops",
    "no_photos_note": "First one: a long dinner table at a friend's studio.",
    "links": "lu.ma/rosa-fixture\n@rosafixture",
}


# ---------------------------------------------------------------- fixtures

@pytest.fixture(scope="session")
def base_url():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=str(ROOT))
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


@pytest.fixture(scope="session")
def browser():
    kind = os.environ.get("KANPAI_BROWSER", "chromium")
    with sync_playwright() as p:
        bt = getattr(p, kind)
        kwargs = {}
        exe = os.environ.get("KANPAI_CHROME")
        if kind == "chromium" and not exe and Path("/usr/bin/google-chrome").exists():
            try:
                b = bt.launch()
            except Exception:
                b = bt.launch(executable_path="/usr/bin/google-chrome")
        else:
            if exe:
                kwargs["executable_path"] = exe
            b = bt.launch(**kwargs)
        yield b
        b.close()


class Net:
    """Routes every request. Local files pass, Formspree gets a stub, anything else is an escape."""

    def __init__(self):
        self.sent = []          # Formspree payloads
        self.escaped = []       # any other external request
        self.mode = "ok"        # ok | fail | slow
        self.delay = 0

    def handle(self, route):
        url = route.request.url
        host = urlparse(url).hostname or ""
        if host in ("127.0.0.1", "localhost"):
            return route.continue_()
        if FORMSPREE in host:
            self.sent.append(json.loads(route.request.post_data or "{}"))
            if self.delay:
                time.sleep(self.delay)
            if self.mode == "fail":
                return route.fulfill(status=500, content_type="application/json", body='{"error":"stub failure"}')
            return route.fulfill(status=200, content_type="application/json", body='{"ok":true}')
        self.escaped.append(url)
        return route.abort()


@pytest.fixture
def ctx(browser):
    net = Net()
    c = browser.new_context(viewport={"width": 1280, "height": 900}, reduced_motion="reduce")
    c.route("**/*", net.handle)
    c.net = net
    yield c
    c.close()
    assert net.escaped == [], f"External requests escaped the stub: {net.escaped}"


@pytest.fixture
def page(ctx, base_url):
    pg = ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(base_url + "/host/")
    pg.evaluate("localStorage.removeItem('kanpai-host-draft')")
    pg.reload()
    pg.errors = errors
    yield pg
    assert errors == [], errors


# ---------------------------------------------------------------- helpers

def step(pg):
    return pg.evaluate("[...document.querySelectorAll('.hstep')].findIndex(s => s.classList.contains('on'))")


def err(pg):
    return pg.inner_text(".hstep.on .err")


def nxt(pg):
    pg.click(".hstep.on [data-next]", force=True)
    pg.wait_for_timeout(60)


def tick(pg, value, name=None):
    sel = f".hstep.on input[value=\"{value}\"]" + (f"[name={name}]" if name else "")
    pg.check(sel, force=True)


def fill_to_review(pg, archive=False):
    pg.fill("[name=name]", HOST["name"]); pg.fill("[name=email]", HOST["email"]); nxt(pg)
    pg.fill("[name=community]", HOST["community"]); pg.fill("textarea[name=description]", HOST["description"])
    tick(pg, "Salon"); tick(pg, "Monthly")
    pg.fill("[name=headcount]", HOST["headcount"]); pg.fill("[name=location]", HOST["location"])
    pg.fill("textarea[name=audience]", HOST["audience"]); nxt(pg)
    tick(pg, "Cash"); tick(pg, "Space"); tick(pg, "Recurring (every event)")
    pg.select_option("[name=cash_amount]", "$500–$1k"); tick(pg, "Social shoutout")
    pg.fill("textarea[name=sponsor_fit]", HOST["sponsor_fit"]); pg.fill("textarea[name=wont_accept]", HOST["wont_accept"]); nxt(pg)
    pg.fill("textarea[name=no_photos_note]", HOST["no_photos_note"]); pg.fill("textarea[name=links]", HOST["links"]); nxt(pg)
    pg.check("[name=sponsor_ok]", force=True)
    if archive:
        pg.check("[name=archive_ok]", force=True)
    nxt(pg)
    assert step(pg) == 5


# ---------------------------------------------------------------- homepage

@pytest.mark.parametrize("which,heading", [("event", "Tell us about your event."), ("regular", "Set up your host page.")])
def test_homepage_host_entries_go_to_intake(ctx, base_url, which, heading):
    pg = ctx.new_page(); pg.goto(base_url + "/")
    assert pg.locator("main [data-open=intent]").count() >= 3
    pg.locator("main [data-open=intent]").first.click()
    pg.click(f"a.pick[href='/host/?for={which}']"); pg.wait_for_url(f"**/host/?for={which}")
    assert pg.inner_text(".intro h1") == heading
    assert "anywhere in the US" in pg.inner_text(".scope")


def test_short_host_waitlist_carries_into_intake(ctx, base_url):
    pg = ctx.new_page(); pg.goto(base_url + "/")
    pg.locator("main [data-open=intent]").first.click(); pg.click("[data-step=intent] [data-go=host]")
    f = "form[data-role=host] "
    pg.fill(f + "[name=name]", HOST["name"]); pg.fill(f + "[name=email]", HOST["email"]); pg.fill(f + "[name=community]", HOST["community"])
    pg.click(f + "[type=submit]"); pg.wait_for_selector("[data-step=done]:not([hidden])")
    assert ctx.net.sent[-1]["role"] == "Host"
    pg.click("[data-step=done] a[href='/host/?for=regular']"); pg.wait_for_url("**/host/?for=regular")
    assert pg.input_value("[name=name]") == HOST["name"] and pg.input_value("[name=community]") == HOST["community"]


def test_event_mode_relaxes_frequency_and_survives_refresh(ctx, base_url):
    pg = ctx.new_page(); pg.goto(base_url + "/host/?for=event")
    pg.fill("[name=name]", HOST["name"]); pg.fill("[name=email]", HOST["email"]); nxt(pg)
    pg.fill("[name=community]", HOST["community"]); pg.fill("textarea[name=description]", HOST["description"])
    tick(pg, "Dinner"); pg.fill("[name=location]", HOST["location"]); nxt(pg)   # no frequency, headcount, audience or date
    assert step(pg) == 2 and pg.is_checked("input[value='One event']")
    tick(pg, "Food"); nxt(pg); assert step(pg) == 3
    pg.goto(base_url + "/host/"); pg.wait_for_timeout(60)
    assert step(pg) == 3 and pg.inner_text(".intro h1") == "Tell us about your event."
    pg.fill("textarea[name=no_photos_note]", HOST["no_photos_note"]); nxt(pg)
    pg.check("[name=sponsor_ok]", force=True); nxt(pg)
    assert pg.inner_text("[type=submit]") == "Send my application"
    pg.click("[type=submit]"); pg.wait_for_selector("#done:not([hidden])")
    assert ctx.net.sent[-1]["intent"] == "Upcoming event"


def test_homepage_sponsor_signup_and_city_waitlist_are_stubbed(ctx, base_url):
    pg = ctx.new_page(); pg.goto(base_url + "/")
    pg.click(".hxb [data-open=sponsor], [data-open=sponsor] >> nth=0")
    f = "form[data-role=sponsor] "
    pg.fill(f + "[name=name]", "Sam Fixture"); pg.fill(f + "[name=email]", "sam@example.test")
    pg.click(f + "[type=submit]"); pg.wait_for_selector("[data-step=done]:not([hidden])")
    assert ctx.net.sent[-1]["role"] == "Startup"
    pg.click("[data-step=done] [data-close]")
    pg.fill("#wl-email", "city@example.test"); pg.fill("#wl-city", "London")
    pg.click("#waitlist [type=submit]"); pg.wait_for_function("document.querySelector('#waitlist .msg').textContent.includes('on the list')")
    assert ctx.net.sent[-1]["source"] == "City waitlist" and ctx.net.sent[-1]["role"] == "Interested"
    assert len(ctx.net.sent) == 2


# ---------------------------------------------------------------- intake validation

def test_scope_is_explained_before_contact_fields(page):
    intro = page.inner_text(".intro")
    assert "anywhere in the US" in intro and "first-time" in intro and "Join the city waitlist" in intro
    assert page.locator(".intro a[href='/#city']").count() == 1


def test_empty_and_malformed_contact(page):
    nxt(page)
    assert step(page) == 0 and err(page) == "Add your name."
    assert page.evaluate("document.activeElement.name") == "name"
    page.fill("[name=name]", HOST["name"]); page.fill("[name=email]", "not-an-email"); nxt(page)
    assert step(page) == 0 and "email" in err(page).lower()
    page.fill("[name=email]", HOST["email"]); page.press("[name=email]", "Enter"); page.wait_for_timeout(60)
    assert step(page) == 1


def test_headcount_range_message_and_multiselect(page):
    page.fill("[name=name]", HOST["name"]); page.fill("[name=email]", HOST["email"]); nxt(page)
    page.fill("[name=community]", HOST["community"]); page.fill("textarea[name=description]", HOST["description"])
    tick(page, "Salon"); tick(page, "Book club"); page.uncheck("input[value='Book club']", force=True); tick(page, "Monthly")
    page.fill("[name=location]", HOST["location"]); page.fill("textarea[name=audience]", HOST["audience"])
    for bad in ["-2", "0", "20000"]:
        page.fill("[name=headcount]", bad); nxt(page)
        assert step(page) == 1 and "between 1 and 10,000" in err(page), (bad, err(page))
    page.fill("[name=headcount]", "35"); nxt(page)
    assert step(page) == 2
    assert page.evaluate("[...document.querySelectorAll('[name=event_type]:checked')].map(i=>i.value)") == ["Salon"]


def test_proof_either_or_and_link_rules(page):
    fill_to_review(page)
    page.click("[data-edit='3']"); page.wait_for_timeout(60)
    assert "One of the two is required" in page.inner_text(".hstep.on .either")
    page.fill("textarea[name=no_photos_note]", ""); nxt(page)
    assert "photo link" in err(page)
    page.fill("[name=photos]", "not a link"); nxt(page)
    assert "https://" in err(page)
    page.fill("[name=photos]", "https://example.test/album"); nxt(page)
    assert step(page) == 4


def test_consent_required_and_archive_defaults_off(page):
    fill_to_review(page)
    page.click("[data-edit='4']"); page.wait_for_timeout(60)
    assert not page.is_checked("[name=archive_ok]")
    page.uncheck("[name=sponsor_ok]", force=True); nxt(page)
    assert step(page) == 4 and "permission" in err(page)


# ---------------------------------------------------------------- review audience

def test_review_splits_sponsor_preview_from_kanpai_details(page):
    fill_to_review(page)
    assert page.inner_text("#sec-review").endswith("Review your submission")
    sponsors = page.inner_text("[data-audience=sponsors]")
    private = page.inner_text("[data-audience=kanpai]")
    for secret in [HOST["email"], HOST["name"], "PRIVATE-BOUNDARY", "PRIVATE-FIT"]:
        assert secret not in sponsors, secret
        assert secret in private, secret
    assert HOST["community"] in sponsors           # unicode and curly quotes round-trip
    assert "lu.ma/rosa-fixture" in sponsors and "@rosafixture" in sponsors
    fields = page.evaluate("window.KANPAI_SPONSOR_FIELDS")
    assert "email" not in fields and "name" not in fields and "wont_accept" not in fields and "sponsor_fit" not in fields
    names = page.evaluate("[...document.querySelectorAll('[data-edit]')].map(b=>b.getAttribute('aria-label'))")
    assert len(names) == len(set(names)) and all(n.startswith("Edit ") for n in names), names
    sizes = page.evaluate("[...document.querySelectorAll('[data-edit]')].map(b=>{const r=b.getBoundingClientRect();return [r.width,r.height]})")
    assert all(w >= 24 and h >= 24 for w, h in sizes), sizes


def test_edit_back_and_refresh_preserve_answers(page):
    fill_to_review(page)
    page.click("[data-edit='2']"); page.wait_for_timeout(60)
    assert step(page) == 2 and page.is_checked("input[value=Cash]")
    page.reload(); page.wait_for_timeout(60)
    assert step(page) == 2 and page.is_checked("input[value=Space]")
    page.click(".hstep.on [data-back]"); page.wait_for_timeout(60)
    assert step(page) == 1 and page.input_value("[name=community]") == HOST["community"]


@pytest.mark.parametrize("bad", ["{not json", '{"d":[1,2]}', '{"d":"x","hstep":3}', "null"])
def test_corrupt_draft_recovers(page, bad):
    page.evaluate("v => localStorage.setItem('kanpai-host-draft', v)", bad)
    page.reload(); page.wait_for_timeout(60)
    assert step(page) == 0
    assert page.input_value("[name=name]") == ""


def test_saved_step_beyond_answers_falls_back(page):
    page.evaluate("localStorage.setItem('kanpai-host-draft', JSON.stringify({v:1,d:{name:'A'},hstep:5}))")
    page.reload(); page.wait_for_timeout(60)
    assert step(page) == 0 and page.input_value("[name=name]") == "A"


# ---------------------------------------------------------------- submission lifecycle

def test_success_sends_once_shows_receipt_and_clears_draft(page, ctx):
    fill_to_review(page)
    page.click("[type=submit]"); page.wait_for_selector("#done:not([hidden])")
    assert len(ctx.net.sent) == 1
    sent = ctx.net.sent[0]
    assert sent["archive_ok"] == "No" and sent["sponsor_ok"] == "Yes" and sent["role"] == "Host"
    assert sent["submission_id"].startswith("KH-") and sent["submission_id"] in sent["_subject"]
    assert sent["community"] == HOST["community"]
    receipt = page.inner_text("#done")
    assert HOST["community"] in receipt and HOST["email"] in receipt and sent["submission_id"] in receipt
    assert page.evaluate("localStorage.getItem('kanpai-host-draft')") is None


def test_failure_keeps_answers_and_retry_uses_same_reference(page, ctx):
    fill_to_review(page)
    ctx.net.mode = "fail"
    page.click("[type=submit]"); page.wait_for_function("document.querySelector('[data-review] .err').textContent.length > 0")
    assert "wasn't sent" in page.inner_text("[data-review] .err")
    assert page.inner_text("[type=submit]") == "Try again"
    assert page.evaluate("localStorage.getItem('kanpai-host-draft')") is not None
    assert step(page) == 5
    ctx.net.mode = "ok"
    page.click("[type=submit]"); page.wait_for_selector("#done:not([hidden])")
    assert len(ctx.net.sent) == 2
    assert ctx.net.sent[0]["submission_id"] == ctx.net.sent[1]["submission_id"]


def test_pending_request_is_single_flight(page, ctx):
    fill_to_review(page)
    ctx.net.delay = 1.5
    page.evaluate("""() => { const b = document.querySelector('[type=submit]');
        b.click(); b.click(); b.dispatchEvent(new KeyboardEvent('keydown', {key:'Enter', bubbles:true}));
        document.getElementById('host').requestSubmit(); }""")
    page.wait_for_timeout(200)
    assert page.is_disabled("[type=submit]")
    assert page.get_attribute("[type=submit]", "aria-busy") == "true"
    page.wait_for_selector("#done:not([hidden])", timeout=8000)
    assert len(ctx.net.sent) == 1


def test_reduced_motion_swaps_without_sliding(page):
    page.fill("[name=name]", HOST["name"]); page.fill("[name=email]", HOST["email"]); nxt(page)
    cls = page.evaluate("document.querySelector('.hstep.on').className")
    assert "in-fwd" not in cls and step(page) == 1


# ---------------------------------------------------------------- layout

@pytest.mark.parametrize("width", [320, 390, 430, 768, 1440])
def test_no_horizontal_overflow(browser, base_url, width):
    net = Net()
    c = browser.new_context(viewport={"width": width, "height": 860}, reduced_motion="reduce")
    c.route("**/*", net.handle)
    pg = c.new_page(); pg.goto(base_url + "/host/")
    pg.evaluate("localStorage.removeItem('kanpai-host-draft')"); pg.reload()
    out = ROOT / "tests" / "screenshots"; out.mkdir(exist_ok=True)
    over = []
    for i, setup in enumerate([None, 2, 5]):
        if setup == 2:
            pg.evaluate("localStorage.setItem('kanpai-host-draft', JSON.stringify({v:1,hstep:2,d:{name:'A',email:'a@example.test',community:'C',description:'D',event_type:['Salon'],frequency:['Monthly'],headcount:'30',location:'SF',audience:'A'}}))")
            pg.reload()
        if setup == 5:
            pg.evaluate("localStorage.removeItem('kanpai-host-draft')"); pg.reload()
            fill_to_review(pg)
        pg.wait_for_timeout(100)
        over.append(pg.evaluate("document.documentElement.scrollWidth - innerWidth"))
        pg.screenshot(path=str(out / f"host-{width}-{['start','ask','review'][i]}.png"), full_page=True)
    c.close()
    assert net.escaped == []
    assert max(over) <= 0, over
