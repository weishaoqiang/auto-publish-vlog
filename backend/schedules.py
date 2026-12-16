"""只有本地模板参与短事务。外部模型接入时需拆出带租约的耗时执行阶段。"""

import json

from contents import save
from core import now, one, require, rows, transaction, uid
from creation import Draft, generate
from publishing import transition
from sqlalchemy import text

periods = {"单次": 0, "每天": 86400, "每周": 604800}


def create(db, draft, frequency, due):
    key = uid()
    db.execute(
        text("INSERT INTO schedules VALUES(:id,:payload,:frequency,:due,1)"),
        dict(id=key, payload=draft.model_dump_json(), frequency=frequency, due=due),
    )
    return key


def execute(db, plan, due):
    # 生成异常只回滚当前稿件，仍保留执行日志。
    try:
        with db.begin_nested():
            draft = generate(Draft.model_validate_json(plan["payload"]))
            content = save(db, draft, state="待审核")
            state, message = "成功", draft.topic
    except Exception as err:
        state, message, content = "失败", str(err), None
    db.execute(
        text("INSERT INTO runs VALUES(:id,:plan,:due,:state,:message,:content)"),
        dict(
            id=uid(),
            plan=plan["id"],
            due=due,
            state=state,
            message=message,
            content=content,
        ),
    )


def tick():
    with transaction() as db:
        current = now()
        for item in rows(
            db,
            "SELECT id FROM publications WHERE state='已排期' AND due<=:t",
            t=current,
        ):
            transition(db, item["id"], "待发布")
        for plan in rows(
            db, "SELECT * FROM schedules WHERE enabled=1 AND due<=:t", t=current
        ):
            interval = periods[plan["frequency"]]
            due = plan["due"]
            if interval:
                due += (current - due) // interval * interval
            execute(db, plan, due)
            db.execute(
                text("UPDATE schedules SET enabled=:enabled,due=:due WHERE id=:id"),
                dict(id=plan["id"], enabled=1 if interval else 2, due=due + interval),
            )


def toggle(key):
    with transaction() as db:
        require(one(db, "schedules", key)["enabled"] != 2, "计划已结束")
        db.execute(
            text("UPDATE schedules SET enabled=1-enabled WHERE id=:id"), dict(id=key)
        )


def listing(db):
    plans = rows(db, "SELECT * FROM schedules ORDER BY rowid DESC")
    for plan in plans:
        plan["draft"] = json.loads(plan.pop("payload"))
    return plans


def logs(db):
    return rows(db, "SELECT * FROM runs ORDER BY rowid DESC LIMIT 100")
