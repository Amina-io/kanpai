import pytest
@pytest.mark.parametrize("slug", ["privacy", "terms"])
@pytest.mark.parametrize("width", [320, 1440])
def test_legal_pages(ctx, base_url, slug, width):
    pg = ctx.new_page(); pg.set_viewport_size({"width": width, "height": 860}); pg.goto(f"{base_url}/{slug}/")
    assert pg.inner_text("h1").lower() == slug and pg.evaluate("document.documentElement.scrollWidth-innerWidth") <= 0
    pg.screenshot(path=f"tests/screenshots/{slug}-{width}.png", full_page=True)
def test_links_everywhere(ctx, base_url):
    for p in ["/", "/host/", "/sponsors/start/"]:
        pg = ctx.new_page(); pg.goto(base_url + p)
        assert pg.locator("footer a[href='/privacy/']").count() == 1 and pg.locator("footer a[href='/terms/']").count() == 1
        pg.close()
