"""Independent local Chrome and Edge sessions. Only the user can submit the post."""

from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from urllib.parse import urlsplit

from core import BusinessError, require, root
from playwright.sync_api import Error, sync_playwright

pool = ThreadPoolExecutor(max_workers=1)
busy = Lock()
driver = None
contexts = {}
editors = {}
upload_url = "https://creator.douyin.com/creator-micro/content/upload"
used = set()
origin = "https://creator.douyin.com"


def run(action, *args):
    require(busy.acquire(False), "浏览器正在处理另一项操作", 409)
    try:
        return pool.submit(action, *args).result()
    finally:
        busy.release()


def new_context(channel):
    folder = ".douyin-chrome-profile" if channel == "chrome" else ".douyin-profile"
    return driver.chromium.launch_persistent_context(
        str(root / folder),
        channel=channel,
        headless=False,
        chromium_sandbox=True,
        timeout=20000,
    )


def get_page(channel):
    context = contexts.get(channel)
    if context and context.pages:
        try:
            return context.new_page()
        except Error:
            contexts.pop(channel, None)
    context = new_context(channel)
    contexts[channel] = context
    return context.pages[0] if context.pages else context.new_page()


def open_editor(channel="chrome"):
    global driver
    try:
        if not driver:
            driver = sync_playwright().start()
        try:
            page = get_page(channel)
        except Error as exc:
            # Only fall back for a missing executable, never a locked profile or failed login.
            if channel != "chrome" or not any(
                reason in str(exc).lower()
                for reason in (
                    "not found at",
                    "executable doesn't exist",
                    "executable does not exist",
                )
            ):
                raise
            page = get_page("msedge")
        page.set_default_timeout(4000)
        page.goto(upload_url, wait_until="commit", timeout=20000)
        page.bring_to_front()
        return page
    except Error:
        raise BusinessError(
            "无法打开抖音，请检查 Chrome 或 Edge 安装及网络，关闭占用专用浏览器的其他实例。"
        )


def prepare(page):
    # Login may redirect to the dashboard instead of returning to the upload tab.
    try:
        page.locator("#header-avatar:visible").or_(
            page.get_by_text("发布视频", exact=True).first
        ).first.wait_for(state="visible", timeout=180000)
    except Error:
        raise BusinessError("未检测到登录完成，请在投稿浏览器登录后重新点击一键投稿。")
    if urlsplit(page.url).path.rstrip("/") != "/creator-micro/content/upload":
        page.goto(upload_url, wait_until="domcontentloaded", timeout=20000)
    require(page.url.startswith(upload_url), "未进入抖音投稿页，请检查登录状态")
    try:
        page.get_by_text("发布图文", exact=True).filter(visible=True).last.click(
            timeout=15000
        )
        page.get_by_role("button", name="上传图文", exact=True).wait_for(timeout=12000)
    except Error:
        raise BusinessError("未能切换到发布图文，请检查登录状态、弹窗或网络。")


def submit(identity, draft, files, channel="chrome"):
    identity = (channel, identity)
    previous = editors.get(identity)
    if previous:
        try:
            previous.bring_to_front()
            if previous.url.startswith(origin + "/creator-micro/content/"):
                return "此稿已尝试上传，已切回原页面。请检查内容，如需重试请先关闭该投稿标签页。"
        except Error:
            pass
    page = open_editor(channel)
    try:
        prepare(page)
        return fill(page, draft, files)
    except Error:
        raise BusinessError("页面已关闭或响应超时，请检查抖音编辑页，避免重复上传。")
    finally:
        if page in used:
            editors[identity] = page
            page.once(
                "close",
                lambda *_: (
                    editors.pop(identity, None)
                    if editors.get(identity) is page
                    else None
                ),
            )


def fill(page, draft, files):
    url = urlsplit(page.url)
    require(
        url.scheme == "https"
        and url.netloc == "creator.douyin.com"
        and url.path.rstrip("/") == "/creator-micro/content/upload",
        "请在辅助窗口登录并打开图文投稿页",
    )
    require(page not in used, "本页已尝试上传，请检查编辑页")
    upload = page.locator("input[type=file][multiple]")
    matches = [el for el in upload.all() if image_only(el.get_attribute("accept"))]
    require(
        len(matches) == 1,
        "无法确认图文上传区域，已停止。请检查抖音页面是否有弹窗或已进入编辑状态。",
    )
    require(
        not matches[0].evaluate("e => e.files.length"), "已有图片，请使用空白投稿页"
    )
    title = page.locator('input[placeholder*="标题"]:visible')
    body = page.locator(
        'textarea[placeholder*="描述"]:visible, .zone-container[contenteditable=true]:visible, [contenteditable=true][data-placeholder*="描述"]:visible, .public-DraftEditor-content[contenteditable=true]:visible, .ProseMirror[contenteditable=true]:visible, [data-slate-editor=true][contenteditable=true]:visible, [contenteditable=true][data-lexical-editor=true]:visible'
    )
    for field in (title, body):
        require(all(empty(el) for el in field.all()), "已有文案，请使用空白投稿页")
    used.add(page)
    page.once("close", lambda *_: used.discard(page))
    matches[0].set_input_files(files)
    if not body.count() and not title.count():
        title.first.wait_for(state="visible", timeout=25000)
    if (
        not body.count()
        and urlsplit(page.url).path == "/creator-micro/content/post/image"
    ):
        candidates = page.locator('[contenteditable="true"]:visible')
        if candidates.count() == 1:
            body = candidates
    missing = []
    for field, value, name in [
        (title, draft.title, "标题"),
        (body, draft.body, "正文"),
    ]:
        if not value:
            continue
        try:
            field.wait_for(state="visible", timeout=12000)
            if not page.url.startswith(origin + "/creator-micro/content/") or not empty(
                field
            ):
                missing.append(name)
                continue
            if name == "正文" and field.evaluate("e=>e.isContentEditable"):
                field.click()
                for index, line in enumerate(value.split("\n")):
                    if index:
                        field.press("Shift+Enter")
                    if line:
                        page.keyboard.insert_text(line)
            else:
                field.fill(value)
            field.blur()
            if read(field).strip() != value.strip():
                missing.append(name)
        except Error:
            missing.append(name)
    return (
        "已选择图片，请检查上传结果、顺序和话题。"
        + (
            "请手动核对并补填" + "、".join(missing) + "。"
            if missing
            else "已填写文案。"
        )
        + "请在抖音确认发布。"
    )


def image_only(accept):
    types = [s.strip().lower() for s in (accept or "").split(",") if s.strip()]
    return types and all(
        s.startswith("image/")
        or s in (".png", ".jpg", ".jpeg", ".webp", ".heic", ".bmp", ".gif")
        for s in types
    )


def read(field):
    return (
        field.evaluate("e => e.value ?? e.innerText")
        .replace("\u200b", "")
        .replace("\ufeff", "")
    )


def empty(field):
    return not read(field).strip()
