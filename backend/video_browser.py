"""Prepare a dedicated editor, then require a second operator action to upload."""

import re
from time import monotonic
from urllib.parse import urlsplit

import assistant_browser as browser
from core import BusinessError, require, uid
from playwright.sync_api import Error

pending = {}


def account(page):
    url = urlsplit(page.url)
    require(
        url.scheme == "https"
        and url.netloc == "creator.douyin.com"
        and url.path.startswith("/creator-micro/content/"),
        "投稿页已改变，已停止",
    )
    avatar = page.locator("#header-avatar:visible")
    require(avatar.count() == 1, "无法核对账号，请检查登录或改用手动投稿")
    mark = avatar.evaluate("""e=>e.getAttribute('data-user-id')||e.closest('[data-user-id]')?.dataset.userId||
    e.querySelector('img')?.src||e.src||e.title||e.innerText.trim()||
    (getComputedStyle(e).backgroundImage.startsWith('url(')?getComputedStyle(e).backgroundImage:'')""")
    require(mark, "无法识别账号，请手动投稿")
    return mark


def prepare_video(identity):
    page = browser.open_editor(identity[2])
    try:
        page.locator("#header-avatar:visible").or_(
            page.get_by_text("发布视频", exact=True)
        ).first.wait_for(timeout=180000)
        if page.url.rstrip("/") != browser.upload_url:
            page.goto(browser.upload_url, wait_until="domcontentloaded", timeout=20000)
        video_input = page.locator(
            'input[type=file][accept*="video" i],input[type=file][accept*=".mp4" i]'
        )
        if not video_input.count():
            page.get_by_text("发布视频", exact=True).filter(visible=True).last.click(
                timeout=12000
            )
        video_input.first.wait_for(state="attached", timeout=15000)
        page.locator("#header-avatar:visible").wait_for(timeout=10000)
        token = uid()
        pending.clear()
        pending[token] = (identity, page, account(page), monotonic() + 180)
        return token
    except Error as exc:
        raise BusinessError(
            "未识别登录账号或视频上传控件，尚未上传。请确认已登录并位于发布视频页。"
        ) from exc


def check_page(page, mark):
    require(account(page) == mark, "账号发生变化，请检查投稿页，已停止填写")


def confirm_in_browser(identity, token):
    """A trusted click confirms the account without clicking any platform button."""
    session = pending.get(token)
    require(session and session[0] == identity, "请重新核对投稿账号")
    _, page, mark, _ = session
    try:
        check_page(page, mark)
        # Keep the account visible while the operator checks it.
        accepted = page.evaluate("""() => new Promise(resolve=>{
          const tip=document.createElement('div');
          tip.id='shiguang-account-tip';
          tip.style.cssText='position:fixed;bottom:24px;left:50%;transform:translateX(-50%);z-index:2147483647';
          const box=tip.attachShadow({mode:'closed'});
          box.innerHTML='<div style="background:#28274b;color:white;padding:18px;border-radius:12px;font:16px Microsoft YaHei">拾光 · 请先核对抖音账号。将上传视频、封面和文案，尝试存草稿，不发布。<br><button type="button" style="margin-top:12px;padding:8px">账号正确，上传并存草稿</button> <button type="button" style="padding:8px">取消</button></div>';
          const finish=v=>{tip.remove();resolve(v)};
          const timer=setTimeout(()=>finish(false),150000);
          box.querySelectorAll('button').forEach((b,i)=>b.onclick=e=>{
            if(!e.isTrusted)return;
            e.stopPropagation();clearTimeout(timer);finish(i===0)
          });
          document.body.appendChild(tip);
        })""")
        require(accepted, "已取消或确认超时，视频未上传。")
        check_page(page, mark)
    except Error as exc:
        raise BusinessError("账号确认窗口已关闭，视频未上传。") from exc
    except BusinessError:
        pending.pop(token, None)
        raise


def prepare_confirmed(identity):
    token = prepare_video(identity)
    confirm_in_browser(identity, token)
    return token


def save_draft(page, mark):
    check_page(page, mark)
    button = page.get_by_role(
        "button",
        name=re.compile(r"^(保存草稿|存草稿|存为草稿|保存到草稿箱|存入草稿箱)$"),
    )
    if button.count() != 1 or not button.is_enabled():
        return "未找到唯一可用的存草稿按钮，请在原编辑页手动保存。"
    success = page.get_by_text(
        re.compile(
            r"^(草稿保存成功|保存草稿成功|已保存至草稿箱|已存入草稿箱|已保存到草稿箱|保存至草稿箱成功|已保存草稿|草稿已保存|存草稿成功)[！!。]?$"
        )
    ).filter(visible=True)
    if success.count():
        return "页面已有草稿提示，请核对草稿箱，未重复保存。"
    # Never press a generic confirmation, scheduling or publish control.
    button.click(timeout=4000)
    for _ in range(50):
        url = urlsplit(page.url)
        if url.scheme != "https" or url.netloc != "creator.douyin.com":
            break
        if (
            page.get_by_text(
                re.compile("草稿保存失败|保存草稿失败|保存失败|上传失败|处理失败")
            )
            .filter(visible=True)
            .count()
        ):
            return "平台提示保存失败，请保留编辑页检查并手动保存。"
        if success.count():
            return "抖音提示草稿已保存，请在当前账号的创作者中心核对。尚未发布。"
        page.wait_for_timeout(200)
    return "已点击存草稿，未收到明确成功提示。请先检查草稿箱，勿重复上传。"


def fill_video(identity, token, path, row, cover):
    session = pending.pop(token, None)
    require(
        session and session[0] == identity and session[3] > monotonic(),
        "账号确认已失效，请核对后重新开始",
    )
    _, page, mark, _ = session
    try:
        check_page(page, mark)
        page.evaluate("document.getElementById('shiguang-account-tip')?.remove()")
        require(
            page.url.split("?")[0].rstrip("/") == browser.upload_url
            and page not in browser.used,
            "请使用空白视频投稿页",
        )
        fields = page.locator("input[type=file]").all()
        matches = [
            el
            for el in fields
            if any(
                t.strip().lower() in ("video/*", "video/mp4", ".mp4")
                for t in (el.get_attribute("accept") or "").split(",")
            )
        ]
        require(
            len(matches) == 1 and not matches[0].evaluate("e=>e.files.length"),
            "无法确认空白视频上传区域，请改为手动投稿",
        )
        existing = page.locator(
            'input[placeholder*="标题"]:visible,textarea[placeholder*="描述"]:visible,[contenteditable=true]:visible'
        )
        require(
            all(browser.empty(field) for field in existing.all()),
            "已有文案，请使用空白投稿页",
        )
        check_page(page, mark)
        browser.used.add(page)
        page.once("close", lambda *_: browser.used.discard(page))
        matches[0].set_input_files(str(path), timeout=120000)
        failed = (
            page.get_by_text("上传失败", exact=False)
            .or_(page.get_by_text("处理失败", exact=False))
            .or_(page.get_by_text("转码失败", exact=False))
        )
        ready = (
            page.get_by_text("重新上传", exact=True)
            .or_(page.get_by_text("上传成功", exact=True))
            .or_(page.get_by_text("更换视频", exact=True))
        )
        processing = (
            page.locator("[role=progressbar]:visible")
            .or_(page.get_by_text("上传中"))
            .or_(page.get_by_text("处理中"))
            .or_(page.get_by_text("转码中"))
        )
        deadline = monotonic() + 300
        ready_since = None
        while monotonic() < deadline:
            check_page(page, mark)
            require(
                not failed.filter(visible=True).count(),
                "抖音提示视频上传或处理失败，请检查文件和网络",
            )
            if (
                ready.filter(visible=True).count()
                and not processing.filter(visible=True).count()
            ):
                if ready_since is None:
                    ready_since = monotonic()
                elif monotonic() - ready_since >= 1.5:
                    break
            else:
                ready_since = None
            page.wait_for_timeout(800)
        else:
            raise BusinessError("未确认视频处理完成，请检查原投稿页，避免重复上传")
        title = page.locator('input[placeholder*="标题"]:visible')
        body = page.locator(
            'textarea[placeholder*="描述"]:visible,.zone-container[contenteditable=true]:visible,.ProseMirror[contenteditable=true]:visible,[data-slate-editor=true][contenteditable=true]:visible'
        )
        missing = []
        for field, value, label in [
            (title, row["title"], "标题"),
            (body, (row["body"] + "\n" + row["topics"]).strip(), "正文和话题"),
        ]:
            check_page(page, mark)
            if field.count() != 1 or not browser.empty(field):
                missing.append(label)
                continue
            field.fill(value)
            field.blur()
            if browser.read(field).strip() != value:
                missing.append(label)
        check_page(page, mark)
        area = page.locator(
            'input[type=file][aria-label*="封面"],[aria-label*="封面"] input[type=file]'
        )
        if (
            area.count() == 1
            and browser.image_only(area.get_attribute("accept"))
            and not area.evaluate("e=>e.files.length")
        ):
            area.set_input_files(
                {"name": "cover.jpg", "mimeType": "image/jpeg", "buffer": cover}
            )
        else:
            missing.append("封面（请下载 JPG 后手动选择）")
        check_page(page, mark)
        require(
            not failed.filter(visible=True).count(), "平台提示处理失败，请核对投稿页"
        )
        result = save_draft(page, mark)
        return result + (
            " 请核对并补齐：" + "、".join(missing) + "。" if missing else ""
        )
    except Error as exc:
        raise BusinessError(
            "浏览器响应超时或页面已关闭，请先检查原投稿页，避免重复上传。"
        ) from exc
