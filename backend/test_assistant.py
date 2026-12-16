"""Offline browser regression check. All requests are intercepted."""

import assistant_browser as helper
from core import BusinessError
from creation import Draft
from playwright.sync_api import sync_playwright


def test_editor():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page()
        page.route(
            "**/*",
            lambda route: route.fulfill(
                content_type="text/html",
                body="""
        <meta charset="utf-8"><input multiple type=file accept="image/png,image/jpeg">
        <input placeholder="填写标题"><div data-slate-editor="true" contenteditable="true">&#8203;&#65279;</div>
        <button onclick="window.posted=true">发布</button>""",
            ),
        )
        draft = Draft(topic="测试", title="周末", body="山野 #旅行")
        files = [
            {"name": n, "mimeType": "image/png", "buffer": b"x"}
            for n in ("b.png", "a.png")
        ]
        page.goto(helper.origin + "/creator-micro/content/upload")
        title = page.get_by_placeholder("填写标题")
        assert helper.empty(page.locator("[contenteditable]"))
        page.locator("[contenteditable]").fill("保留正文")
        assert not helper.empty(page.locator("[contenteditable]"))
        page.locator("[contenteditable]").fill("\u200b")
        title.fill("保留")
        try:
            helper.fill(page, draft, files)
            raise AssertionError("existing title overwritten")
        except BusinessError:
            assert title.input_value() == "保留"
        title.fill("")
        helper.fill(page, draft, files)
        assert title.input_value() == draft.title
        assert helper.read(page.locator("[contenteditable]")) == draft.body
        assert page.locator("[type=file]").evaluate(
            "e=>Array.from(e.files,f=>f.name)"
        ) == ["b.png", "a.png"]
        assert not page.evaluate("window.posted")
        try:
            helper.fill(page, draft, files)
            raise AssertionError("repeat upload")
        except BusinessError:
            pass
        browser.close()


def test_one_click():
    from unittest.mock import patch

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True, timeout=10000)
        page = browser.new_page()

        def route(r):
            html = """<meta charset="utf-8"><button>发布视频</button>
            <button onclick="document.querySelector('section').hidden=false">发布图文</button>
            <section hidden><button>上传图文</button>
            <input multiple type=file accept="image/png" onchange="document.querySelector('article').hidden=false; history.pushState({},'', '/creator-micro/content/post/image')"></section>
            <article hidden><input placeholder="添加作品标题"><div contenteditable="true">&#8203;</div>
            <button onclick="window.posted=true">发布</button></article>"""
            if r.request.url.endswith("/manage"):
                html = '<div id="header-avatar">已登录</div>'
            r.fulfill(content_type="text/html", body=html)

        page.route("**/*", route)
        page.goto(helper.origin + "/creator-micro/content/manage")
        draft = Draft(topic="测试", title="标题", body="一行\n\n另一行 #旅行")
        files = [{"name": "01.png", "mimeType": "image/png", "buffer": b"x"}]
        with patch.object(helper, "open_editor", return_value=page) as opened:
            result = helper.submit(("test", 1), draft, files)
            assert "已填写文案" in result, (
                result,
                helper.read(page.locator("[contenteditable]")),
            )
            assert page.get_by_placeholder("添加作品标题").input_value() == draft.title
            assert helper.read(page.locator("[contenteditable]")).strip() == draft.body
            assert "切回" in helper.submit(("test", 1), draft, files)
            assert opened.call_count == 1 and not page.evaluate("window.posted")
        browser.close()


if __name__ == "__main__":
    test_editor()
    test_one_click()
