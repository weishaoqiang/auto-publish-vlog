"""抖音手动发布。提醒、导出和用户回填相互独立。"""

import io
import zipfile

from catalog import file, poster
from core import now, one, require, uid
from sqlalchemy import text


def cancel(db, key):
    db.execute(
        text(
            "UPDATE publications SET state='已取消' WHERE content=:id AND state IN ('已排期','待发布')"
        ),
        {"id": key},
    )


def schedule(db, key, due):
    item = one(db, "contents", key)
    db.execute(
        text("INSERT INTO publications VALUES(:id,:key,:version,:due,'已排期',NULL)"),
        dict(id=uid(), key=key, version=item["version"], due=due),
    )


def transition(db, key, target):
    record = one(db, "publications", key)
    require(record["state"] in ("待发布", "已排期"), "排期已失效", 409)
    if target == "已手动发布":
        require(record["state"] == "待发布", "尚未到期", 409)
    args = dict(
        id=key,
        state=target,
        t=now(),
        content=record["content"],
        confirmed=now() if target == "已手动发布" else None,
    )
    db.execute(
        text("UPDATE publications SET state=:state,confirmed=:confirmed WHERE id=:id"),
        args,
    )
    if target == "已取消":
        args["state"] = "待审核"
    db.execute(
        text("UPDATE contents SET state=:state,updated=:t WHERE id=:content"), args
    )


def export(db, draft):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr("文案.txt", draft.title + "\n\n" + draft.body)
        if not draft.images:
            archive.writestr("01.png", poster(draft.topic))
        for i, key in enumerate(draft.images, 1):
            path = file(db, key)
            archive.write(path, f"{i:02}" + path.suffix)
    return output.getvalue()
