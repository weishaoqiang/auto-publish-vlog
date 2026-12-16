"""A completed render is an implicit draft. Only operator actions persist changes."""

import json
from threading import Lock
from typing import Literal

import video
from core import engine, now, one, require, rows, storage, transaction
from fastapi import APIRouter
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/v1/video-posts")
sending = Lock()
query = """SELECT r.id,r.clip,r.created,r.settings,r.filename,c.name,
p.version,p.title,p.body,p.topics,p.due,p.published,p.attempted
FROM renders r JOIN clips c ON c.id=r.clip LEFT JOIN video_posts p ON p.id=r.id
WHERE r.state='已完成' AND r.filename IS NOT NULL"""


def present(row):
    s = row["settings"] = json.loads(row["settings"])
    if not row["version"]:
        row.update(
            version=0,
            title=s.get("cover", {}).get("title", "")[:30],
            body=s.get("post_body", ""),
            topics=s.get("post_topics", ""),
        )
    row["state"] = (
        "已发布"
        if row["published"]
        else "待审核"
        if row["due"] is None
        else "待发布"
        if row["due"] <= now()
        else "已排期"
    )
    return row


def get(db, key, version=None):
    found = rows(db, query + " AND r.id=:id", id=key)
    require(found, "未找到成片", 404)
    row = present(found[0])
    require(version is None or version == row["version"], "稿件已更新，请重新打开", 409)
    return row


def due_count(db):
    return db.scalar(
        text("SELECT count(*) FROM video_posts WHERE due<=:t AND published IS NULL"),
        {"t": now()},
    )


@router.get("")
def listing():
    with Session(engine) as db:
        return [present(r) for r in rows(db, query + " ORDER BY r.rowid DESC")]


def make_cover(row):
    settings = row["settings"]
    return video.cover_image(
        video.Poster(
            clip=row["clip"],
            vertical=settings.get("vertical", False),
            cover=settings.get("cover") or {"time": settings.get("start", 0)},
        )
    ).body


@router.get("/{key}/cover")
def cover(key: str, version: int, download: bool = False):
    with Session(engine) as db:
        row = get(db, key, version)
        data = db.scalar(
            text("SELECT cover FROM video_posts WHERE id=:id"), {"id": key}
        )
    headers = {"Cache-Control": "no-store"}
    if download:
        headers["Content-Disposition"] = (
            f'attachment; filename="cover-{row["id"][:8]}.jpg"'
        )
    return Response(
        content=data or make_cover(row), media_type="image/jpeg", headers=headers
    )


class Change(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    version: int = Field(ge=0)
    action: Literal["save", "approve", "cancel", "publish", "reset"]
    title: str = Field(default="", max_length=30)
    body: str = Field(default="", max_length=1000)
    topics: str = Field(default="", max_length=1000)
    due: int | None = None


@router.post("/{key}")
def change(key: str, item: Change):
    data = None
    if item.action == "approve":
        with Session(engine) as db:
            row = get(db, key, item.version)
        require(row["state"] == "待审核", "请先撤销排期")
        require(item.title and item.body, "请填写投稿标题和正文")
        require(
            len((item.body + "\n" + item.topics).strip()) <= 1000,
            "正文含话题最多 1000 字",
        )
        require(
            item.due is None or now() < item.due < 253402300800,
            "请选择未来时间或立即待发布",
        )
        require((storage / row["filename"]).is_file(), "成片已丢失")
        data = make_cover(row)
    with transaction() as db:
        row = get(db, key, item.version)
        require(not row["published"], "已发布记录不可更改", 409)
        require(not sending.locked(), "正在辅助投稿，请稍后操作", 409)
        if item.action in ("save", "approve"):
            require(row["state"] == "待审核", "请先撤销排期")
            db.execute(
                text("""INSERT INTO video_posts(id,version,title,body,topics,due,cover)
            VALUES(:id,:v,:title,:body,:topics,:due,:cover)
            ON CONFLICT(id) DO UPDATE SET version=excluded.version,title=excluded.title,
            body=excluded.body,topics=excluded.topics,due=excluded.due,cover=excluded.cover"""),
                {
                    "id": key,
                    "v": item.version + 1,
                    "title": item.title,
                    "body": item.body,
                    "topics": item.topics,
                    "due": (item.due or now()) if item.action == "approve" else None,
                    "cover": data,
                },
            )
        else:
            require(row["due"] is not None, "请先审核排期")
            if item.action == "publish":
                require(row["state"] == "待发布", "尚未到期")
                db.execute(
                    text(
                        "UPDATE video_posts SET published=:t,version=version+1 WHERE id=:id"
                    ),
                    {"t": now(), "id": key},
                )
            elif item.action == "reset":
                require(row["attempted"], "尚未尝试投稿")
                db.execute(
                    text(
                        "UPDATE video_posts SET attempted=NULL,version=version+1 WHERE id=:id"
                    ),
                    {"id": key},
                )
            else:
                require(not row["attempted"], "请先确认平台状态并解除投稿锁")
                db.execute(
                    text(
                        "UPDATE video_posts SET due=NULL,cover=NULL,version=version+1 WHERE id=:id"
                    ),
                    {"id": key},
                )
        return get(db, key)


def assist(key, version, channel, token, in_browser=False):
    import assistant_browser as browser
    import video_browser

    require(sending.acquire(False), "正在处理视频投稿", 409)
    try:
        with transaction() as db:
            row = get(db, key, version)
            require(
                row["state"] in ("已排期", "待发布") and not row["attempted"],
                "请先核对排期和上次投稿结果",
                409,
            )
            path = storage / row["filename"]
            require(path.is_file(), "成片已丢失")
            identity = (key, version, channel)
            if token:
                cover_data = one(db, "video_posts", key)["cover"]
                db.execute(
                    text(
                        "UPDATE video_posts SET attempted=:t,version=version+1 WHERE id=:id"
                    ),
                    {"t": now(), "id": key},
                )
        if not token:
            return {
                "token": browser.run(
                    video_browser.prepare_confirmed
                    if in_browser
                    else video_browser.prepare_video,
                    identity,
                )
            }
        return {
            "message": browser.run(
                video_browser.fill_video, identity, token, path, row, cover_data
            )
        }
    finally:
        sending.release()
