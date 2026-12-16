"""稿件保存、版本冲突和排期失效在一个写事务内完成。"""

import json

import publishing
from catalog import file, poster, upload
from core import now, one, require, rows, uid
from creation import Draft
from sqlalchemy import text


def versionData(db, key, version):
    return Draft.model_validate_json(
        db.execute(
            text("SELECT payload FROM versions WHERE content=:id AND version=:v"),
            dict(id=key, v=version),
        ).scalar_one()
    )


def save(db, draft, key=None, version=0, state="草稿"):
    for image in draft.images:
        file(db, image)
    if key:
        current = one(db, "contents", key)
        require(
            current["version"] == version and current["state"] != "已手动发布",
            "稿件已更新或发布，请重新打开",
            409,
        )
        publishing.cancel(db, key)
    else:
        key = uid()
        version = 0
    if state == "已排期" and not draft.images:
        # 固定审核时的海报，避免后续模板调整改变导出结果。
        cover = upload(db, draft.topic + ".png", poster(draft.topic))
        draft = draft.model_copy(update={"images": [cover]})
    args = dict(
        id=key, v=version + 1, state=state, t=now(), payload=draft.model_dump_json()
    )
    db.execute(
        text(
            "INSERT INTO contents VALUES(:id,:v,:state,:t) ON CONFLICT(id) DO UPDATE SET version=:v,state=:state,updated=:t"
        ),
        args,
    )
    db.execute(text("INSERT INTO versions VALUES(:id,:v,:payload)"), args)
    return key


def listing(db):
    result = rows(
        db,
        """SELECT c.*,v.payload,p.id publication,p.due,p.confirmed FROM contents c
 JOIN versions v ON c.id=v.content AND c.version=v.version
 LEFT JOIN publications p ON p.content=c.id AND p.version=c.version AND p.state!='已取消'
 ORDER BY c.updated DESC,c.rowid DESC""",
    )
    for item in result:
        item["draft"] = json.loads(item.pop("payload"))
    return result
