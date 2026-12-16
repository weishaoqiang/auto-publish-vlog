"""HTTP 入口。只监听本机，由独立前端调用。"""

from typing import Literal

import ai_writer
import backup
import catalog
import contents
import legacy
import publishing
import schedules
import video
import video_copy
import video_posts
from core import BusinessError, data, engine, now, one, require, transaction
from creation import Draft, generate
from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

app = FastAPI(title="拾光本地服务")
app.include_router(video.router)
app.include_router(video_copy.router)
app.include_router(video_posts.router)
origins = ["http://127.0.0.1:18763", "http://localhost:18763"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def localOnly(request: Request, call_next):
    if request.headers.get("origin") not in [
        None,
        *origins,
    ] or request.url.hostname not in ["localhost", "127.0.0.1", "testserver"]:
        return JSONResponse({"detail": "只允许本地工作台访问"}, 403)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def invalid(request, err):
    if request.url.path.startswith("/api/v1/video-posts/"):
        return JSONResponse(
            {"detail": "请检查标题（最多 30 字）、正文、话题和排期时间"}, 422
        )
    if request.url.path.startswith("/api/v1/video/copy/"):
        return JSONResponse({"detail": "请检查镜头描述、创作要求、字数和分段时间"}, 422)
    return JSONResponse({"detail": "请检查必填项、主题长度及图片数量"}, 422)


@app.exception_handler(BusinessError)
async def businessError(request, err):
    return JSONResponse({"detail": str(err)}, err.status)


api = "/api/v1"


@app.get(api + "/health")
def health():
    beat = data / "heartbeat"
    return {
        "service": "shiguang",
        "worker": beat.exists() and now() - beat.stat().st_mtime < 12,
    }


@app.get(api + "/workspace")
def workspace():
    with Session(engine) as db:
        return dict(
            videoDue=video_posts.due_count(db),
            aiJobs=ai_writer.listing(db),
            contents=contents.listing(db),
            plans=schedules.listing(db),
            runs=schedules.logs(db),
            materials=catalog.materials(db),
            catalog=catalog.entries(db),
            **health(),
        )


@app.post(api + "/materials")
def addImage(file: UploadFile):
    raw = file.file.read(20 * 1024**2 + 1)
    with transaction() as db:
        return catalog.upload(db, file.filename, raw)


@app.get(api + "/materials/{key}")
def image(key: str):
    with Session(engine) as db:
        return FileResponse(catalog.file(db, key))


@app.get(api + "/poster")
def poster(topic: str):
    require(0 < len(topic) <= 60, "请输入主题")
    return Response(catalog.poster(topic), media_type="image/png")


@app.delete(api + "/materials/{key}")
def removeImage(key: str):
    return catalog.removeImage(key)


class Entry(BaseModel):
    kind: Literal["产品资料", "文案模板"]
    name: str = Field(min_length=1)
    body: str = Field(min_length=1)
    id: str | None = None


@app.post(api + "/catalog")
def entry(item: Entry):
    return catalog.entry(item)


@app.delete(api + "/catalog/{key}")
def delete(key: str):
    return catalog.delete(key)


@app.post(api + "/generate")
def compose(draft: Draft):
    return generate(draft)


class Submission(BaseModel):
    draft: Draft
    id: str | None = None
    version: int = 0
    due: int | None = None
    state: Literal["草稿", "待审核", "已排期"] = "草稿"


@app.post(api + "/contents")
def submit(item: Submission):
    with transaction() as db:
        if item.state == "已排期":
            require(item.due and item.due > now(), "请选择未来时间")
            require(item.draft.title and item.draft.body, "请填写标题和正文")
        key = contents.save(db, item.draft, item.id, item.version, item.state)
        if item.state == "已排期":
            publishing.schedule(db, key, item.due)
        return key


@app.get(api + "/contents/{key}/export")
def download(key: str, version: int):
    with Session(engine) as db:
        one(db, "contents", key)
        draft = contents.versionData(db, key, version)
        return Response(
            publishing.export(db, draft),
            media_type="application/zip",
            headers={"Content-Disposition": "attachment; filename=post.zip"},
        )


@app.post(api + "/publications/{key}/{target}")
def change(key: str, target: Literal["已取消", "已手动发布"]):
    with transaction() as db:
        publishing.transition(db, key, target)


class Plan(BaseModel):
    draft: Draft
    frequency: Literal["每天", "每周", "单次"]
    due: int


@app.post(api + "/schedules")
def plan(item: Plan):
    require(item.due > now(), "请选择未来时间")
    with transaction() as db:
        for image in item.draft.images:
            catalog.file(db, image)
        return schedules.create(db, item.draft, item.frequency, item.due)


@app.post(api + "/schedules/{key}/toggle")
def toggle(key: str):
    return schedules.toggle(key)


@app.post(api + "/backup")
def snapshot():
    return FileResponse(backup.backup(), filename="shiguang.zip")


@app.post(api + "/import")
def importOld(items: list[dict]):
    try:
        return legacy.importOld(items)
    except (KeyError, ValueError, IndexError, TypeError, AttributeError):
        raise HTTPException(422, "旧版数据格式无效，请重新导出")


@app.post(api + "/assistant/video/{key}")
def assist_video(
    request: Request,
    key: str,
    version: int,
    channel: Literal["chrome", "msedge"],
    token: str = "",
    in_browser: bool = False,
):
    require(request.headers.get("origin") in origins, "仅允许工作台操作", 403)
    return video_posts.assist(key, version, channel, token, in_browser)


@app.post(api + "/assistant/prepare/{key}")
def fill_assistant(
    request: Request,
    key: str,
    version: int,
    channel: Literal["chrome", "msedge"] = "chrome",
):
    import assistant_browser as browser

    require(request.headers.get("origin") in origins, "仅允许工作台操作", 403)
    with Session(engine) as db:
        item = one(db, "contents", key)
        require(
            item["version"] == version and item["state"] in ("已排期", "待发布"),
            "请先审核排期并打开最新稿件",
            409,
        )
        draft = contents.versionData(db, key, version)
        files = [str(catalog.file(db, i)) for i in draft.images] or [
            {
                "name": "01.png",
                "mimeType": "image/png",
                "buffer": catalog.poster(draft.topic),
            }
        ]
    return browser.run(browser.submit, (key, version), draft, files, channel)


class AIRequest(BaseModel):
    brief: ai_writer.Brief
    due: int | None = None
    daily: bool = False


@app.post(api + "/ai/jobs")
def create_ai(item: AIRequest, request: Request):
    require(request.headers.get("origin") in origins, "仅允许工作台操作", 403)
    require(not item.daily or item.due, "每日计划需要开始时间")
    require(item.due is None or item.due > now(), "请选择未来时间")
    with transaction() as db:
        return ai_writer.enqueue(db, item.brief, item.due or now(), item.daily)


@app.post(api + "/ai/jobs/{key}/cancel")
def cancel_ai(key: str, request: Request):
    require(request.headers.get("origin") in origins, "仅允许工作台操作", 403)
    with transaction() as db:
        require(one(db, "ai_jobs", key)["state"] == "待创作", "任务已开始或已结束")
        db.execute(
            text("UPDATE ai_jobs SET state='已取消',daily=0 WHERE id=:id"), {"id": key}
        )
