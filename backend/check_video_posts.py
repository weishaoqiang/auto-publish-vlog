"""Local workflow and intercepted browser tests. Never contact Douyin."""

import os
import tempfile
from pathlib import Path
from unittest.mock import patch


def run():
    with tempfile.TemporaryDirectory() as folder:
        os.environ["SHIGUANG_HOME"] = folder
        import backup
        import core
        import video
        import video_browser as vb
        import video_posts as posts
        from fastapi import UploadFile
        from migrate import migrate
        from playwright.sync_api import sync_playwright

        def rejected(action):
            try:
                action()
            except core.BusinessError:
                return
            raise AssertionError("Invalid transition accepted")

        migrate()
        try:
            video.ff(
                ["-f", "lavfi", "-i", "color=s=320x180:d=2", "clip.mp4"], folder, 30
            )
            with (Path(folder) / "clip.mp4").open("rb") as f:
                clip = video.upload(UploadFile(f, filename="clip.mp4"))
            key = video.submit(
                video.Edit(
                    clip=clip,
                    start=0,
                    end=2,
                    captions=[],
                    post_body="正文",
                    post_topics="#门店",
                )
            )
            assert not posts.listing()
            video.tick()
            row = posts.listing()[0]
            assert row["body"] == "正文" and row["state"] == "待审核"

            def change(v, action, due=None):
                return posts.change(
                    key,
                    posts.Change(
                        version=v,
                        action=action,
                        title="视频标题",
                        body="正文",
                        topics="#门店",
                        due=due,
                    ),
                )

            with patch.object(posts, "now", return_value=100):
                change(0, "save")
                rejected(lambda: change(0, "save"))
                assert change(1, "approve", 200)["state"] == "已排期"
                rejected(lambda: change(2, "publish"))
                assert change(2, "cancel")["state"] == "待审核"
                change(3, "approve", 200)
            with patch.object(posts, "now", return_value=201), core.transaction() as db:
                assert posts.due_count(db) == 1
            assert posts.listing()[0]["state"] == "待发布"
            cover = posts.cover(key, 4).body
            assert cover[:2] == b"\xff\xd8"
            archive = backup.backup()
            change(4, "publish")
            rejected(lambda: change(5, "publish"))
            backup.restore(archive)
            assert posts.cover(key, 4).body == cover
            with sync_playwright() as p:
                browser = p.chromium.launch(channel="chrome", headless=True)
                for mode in ["switched", "failed", "ok"]:
                    page = browser.new_page()
                    page.set_default_timeout(2000)
                    page.route(
                        "**/*",
                        lambda r: r.fulfill(
                            content_type="text/html",
                            body="""
                    <meta charset=utf-8><div id=header-avatar data-user-id="one">账号</div>
                    <div>发布视频</div><input type=file accept="video/mp4" onchange="document.querySelector('span').textContent=window.statusText">
                    <span></span><input placeholder="标题"><textarea placeholder="描述"></textarea>
                    <input type=file aria-label="上传封面" accept="image/jpeg">
                    <button onclick="this.textContent='草稿保存成功'">存草稿</button>
                    <button onclick="window.posted=true">发布</button>""",
                        ),
                    )
                    page.goto(vb.browser.upload_url)
                    page.evaluate(
                        "t=>window.statusText=t",
                        "上传失败" if mode == "failed" else "上传成功",
                    )
                    v = posts.listing()[0]["version"]
                    with (
                        patch.object(
                            vb.browser,
                            "run",
                            side_effect=lambda action, *args: action(*args),
                        ),
                        patch.object(vb.browser, "open_editor", return_value=page),
                    ):

                        def send(token, v=v):
                            return posts.assist(key, v, "chrome", token)

                        token = send("")["token"]
                        if mode == "switched":
                            page.locator("#header-avatar").evaluate(
                                "e=>e.dataset.userId='two'"
                            )
                        if mode != "ok":
                            rejected(lambda token=token: send(token))
                            assert not page.locator("textarea").input_value()
                            if mode == "switched":
                                assert not page.locator("input").first.evaluate(
                                    "e=>e.files.length"
                                )
                            change(v + 1, "reset")
                        else:
                            assert "草稿已保存" in send(token)["message"]
                            assert (
                                page.locator("textarea").input_value() == "正文\n#门店"
                            )
                            assert (
                                page.locator("input").last.evaluate(
                                    "e=>e.files[0].name"
                                )
                                == "cover.jpg"
                            )
                            rejected(lambda token=token: send(token))
                            rejected(lambda v=v: posts.assist(key, v + 1, "chrome", ""))
                            assert posts.listing()[0]["state"] == "待发布"
                            assert change(v + 1, "publish")["state"] == "已发布"
                        assert not page.evaluate("window.posted")
                    if mode == "ok":
                        assert "未找到" in vb.save_draft(page, "one")
                        page.evaluate(
                            """()=>{const b=document.querySelector('button');b.textContent='保存草稿';b.onclick=()=>b.textContent='草稿保存失败'}"""
                        )
                        assert "保存失败" in vb.save_draft(page, "one")
                        assert not page.evaluate("window.posted")
                    page.close()
                browser.close()
            print("video posts OK")
        finally:
            core.engine.dispose()


if __name__ == "__main__":
    run()
