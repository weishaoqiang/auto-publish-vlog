"""只在旧版迁移时读取浏览器导出的数据。"""

import base64

import catalog
import contents
import publishing
import schedules
from core import require, rows, transaction
from creation import Draft
from sqlalchemy import text


def importOld(items):
    count = 0
    with transaction() as db:
        for item in items:
            if rows(db, "SELECT id FROM imports WHERE id=:id", id=item["id"]):
                continue
            images = [
                catalog.upload(db, "旧版图片", base64.b64decode(raw.split(",", 1)[1]))
                for raw in item.get("images", [])
            ]
            draft = Draft.model_validate({**item, "images": images})
            state = item["state"]
            due = (item.get("at") or 0) // 1000
            if state == "待生成":
                schedules.create(db, draft, "单次", due)
            else:
                require(
                    state in ["草稿", "待审核", "已排期", "待发布", "已手动发布"],
                    "未知状态",
                )
                key = contents.save(db, draft, state=state)
                if state in ["已排期", "待发布", "已手动发布"]:
                    publishing.schedule(db, key, due)
                    if state != "已排期":
                        publishing.transition(db, onePublication(db, key), "待发布")
                    if state == "已手动发布":
                        publishing.transition(db, onePublication(db, key), state)
                        db.execute(
                            text(
                                "UPDATE publications SET confirmed=NULL WHERE content=:key"
                            ),
                            dict(key=key),
                        )
            db.execute(text("INSERT INTO imports VALUES(:id)"), dict(id=item["id"]))
            count += 1
    return count


def onePublication(db, key):
    return rows(db, "SELECT id FROM publications WHERE content=:id", id=key)[0]["id"]
