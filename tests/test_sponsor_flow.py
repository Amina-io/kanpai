"""Sponsor brief (/sponsors/start/) and private portal (/sponsors/). The site's own /api is stubbed here; see api.test.js for the real handlers."""
import json
import pytest
from conftest import Net, ROOT
from test_host_onboarding import fill_to_review


def fill(pg):
    pg.fill("[name=name]", "Sam Fixture"); pg.fill("[name=email]", "sam@example.test")
    pg.check("[name=goals][value=Hiring]", force=True); pg.fill("[name=audience]", "Early founders")
    pg.check("[name=event_type][value=Dinner]", force=True); pg.fill("[name=location]", "San Francisco")
    pg.check("[name=offers][value=Cash]", force=True); pg.select_option("[name=cash_amount]", "$1k–$5k")
    pg.check("[name=sponsorship_type][value='Open to either']", force=True)


def test_brief_validates_saves_draft_and_sends_once(ctx, base_url):
    pg = ctx.new_page(); errors = []; pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(base_url + "/sponsors/start/")
    pg.click("[type=submit]"); assert pg.inner_text(".err") == "Add your name." and not ctx.net.sent
    pg.fill("[name=name]", "Sam"); pg.fill("[name=email]", "nope"); pg.click("[type=submit]"); assert "email" in pg.inner_text(".err")
    fill(pg); pg.uncheck("[name=offers][value=Cash]", force=True); pg.click("[type=submit]"); assert "what could you offer" in pg.inner_text(".err")
    pg.check("[name=offers][value=Cash]", force=True); pg.reload()
    assert pg.input_value("[name=audience]") == "Early founders" and pg.is_checked("[name=offers][value=Cash]")
    ctx.net.mode = "fail"; pg.click("[type=submit]"); pg.wait_for_function("document.querySelector('.err').textContent.includes('weren')")
    ctx.net.mode = "ok"; pg.evaluate("()=>{const b=document.querySelector('[type=submit]');b.click();b.click()}"); pg.wait_for_selector("#done:not([hidden])")
    assert len(ctx.net.sent) == 2
    s = ctx.net.sent[-1]
    assert s["submission_id"] == ctx.net.sent[0]["submission_id"] and s["role"] == "Startup" and s["source"] == "Sponsor brief form"
    assert pg.evaluate("localStorage.getItem('kanpai-sponsor-draft')") is None and errors == []


def test_homepage_sponsor_signup_prefills_brief(ctx, base_url):
    pg = ctx.new_page(); pg.goto(base_url + "/"); pg.locator("main [data-open=sponsor]").first.click()
    f = "form[data-role=sponsor] "; pg.fill(f + "[name=name]", "Sam"); pg.fill(f + "[name=email]", "sam@example.test"); pg.fill(f + "[name=associated_org]", "Acme")
    pg.click(f + "[type=submit]"); pg.wait_for_selector("[data-step=done]:not([hidden])")
    assert not pg.is_visible("[data-step=done] a[href^='/host/']")
    pg.click("[data-step=done] a[href='/sponsors/start/']"); pg.wait_for_url("**/sponsors/start/")
    assert pg.input_value("[name=company]") == "Acme" and pg.input_value("[name=email]") == "sam@example.test"


HOSTS = [{"id": "long-table-1", "title": "Long Table <b>x</b>", "description": "A monthly dinner", "types": ["Dinner"], "frequency": "Monthly", "headcount": "20", "location": "Mission, San Francisco",
          "audience": "Founders", "nextEvent": "", "needs": ["Cash"], "sponsorshipType": "Open to either", "cash": "$500–$1k", "gets": ["Logo on flyer"], "photos": "", "plan": "", "links": ["lu.ma/x", "@x", "javascript:alert(1)"],
          "fit": {"suggested": True, "reasons": ["Their cash ask fits your budget"], "cautions": ["They're also asking for alcoholic drinks"]}}]


def test_portal_login_list_profile_and_interest(ctx, base_url):
    pg = ctx.new_page(); errors = []; pg.on("pageerror", lambda e: errors.append(str(e))); state = {"in": False}
    pg.route("**/api/hosts/", lambda r: r.fulfill(status=200, json={"sponsor": "sam@example.test", "hasBrief": False, "hosts": HOSTS}) if state["in"] else r.fulfill(status=401, json={"error": "x"}))
    def login(r): state["in"] = True; r.fulfill(status=200, json={"ok": True})
    pg.route("**/api/login/", login)
    pg.goto(base_url + "/sponsors/"); pg.fill("#login-form [name=email]", "sam@example.test"); pg.fill("#login-form [name=password]", "pw"); pg.click("#login-form button")
    pg.wait_for_selector(".card"); assert "Suggested for you" in pg.inner_text(".card") and pg.is_visible("#brief-cta")
    assert pg.locator(".card b").count() == 0   # host text is never treated as HTML
    pg.screenshot(path=str(ROOT / "tests/screenshots/portal-list.png"))
    pg.click(".card"); pg.wait_for_selector("#v-host:not([hidden])")
    assert "fits your budget" in pg.inner_text("#h-fit") and pg.locator("#h-facts a[href^='javascript']").count() == 0
    pg.screenshot(path=str(ROOT / "tests/screenshots/portal-host.png"), full_page=True)
    pg.fill("#back-form [name=name]", "Sam"); pg.click("#back-form button"); pg.wait_for_selector("#back-done:not([hidden])")
    assert ctx.net.sent[-1]["interested_in"] == HOSTS[0]["title"] and ctx.net.sent[-1]["email"] == "sam@example.test" and errors == []


def test_host_submission_is_copied_for_approval_after_formspree(ctx, base_url):
    pg = ctx.new_page(); got = []
    pg.route("**/api/intake/", lambda r: (got.append(json.loads(r.request.post_data)), r.fulfill(status=502, json={"ok": False})))
    pg.goto(base_url + "/host/"); fill_to_review(pg); pg.click("[type=submit]"); pg.wait_for_selector("#done:not([hidden])"); pg.wait_for_timeout(100)
    assert len(got) == 1 and got[0]["submission_id"] == ctx.net.sent[0]["submission_id"]   # and a failed copy still shows success


@pytest.mark.parametrize("width", [320, 390, 768, 1440])
def test_brief_no_overflow(browser, base_url, width):
    net = Net(); c = browser.new_context(viewport={"width": width, "height": 860}, reduced_motion="reduce"); c.route("**/*", net.handle)
    pg = c.new_page(); pg.goto(base_url + "/sponsors/start/"); pg.wait_for_timeout(150)
    assert pg.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0
    pg.screenshot(path=str(ROOT / f"tests/screenshots/brief-{width}.png"), full_page=True); c.close()
