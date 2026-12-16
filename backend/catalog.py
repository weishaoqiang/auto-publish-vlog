"""原图按随机文件名保存。海报按主题确定性渲染。"""

from functools import lru_cache
from io import BytesIO

from core import now, one, require, rows, storage, transaction, uid
from core import BusinessError
from PIL import Image, ImageDraw, ImageFont
from sqlalchemy import text


def upload(db, name, raw):
    require(len(raw) <= 20 * 1024**2, "单张图片不能超过 20 MB")
    try:
        with Image.open(BytesIO(raw)) as image:
            suffix = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}[image.format]
            require(image.width * image.height <= 40000000, "图片像素过大")
            image.load()
    except (OSError, KeyError, ValueError, Image.DecompressionBombError):
        raise BusinessError("请上传有效 JPG、PNG 或 WebP 图片")
    key = uid()
    filename = key + "." + suffix
    path = storage / filename
    temp = path.with_suffix(".tmp")
    db.info.setdefault("createdFiles", []).extend([temp, path])
    temp.write_bytes(raw)
    temp.replace(path)
    db.execute(
        text("INSERT INTO materials VALUES(:id,:name,:file,:created)"),
        dict(id=key, name=name, file=filename, created=now()),
    )
    return key


def file(db, key):
    path = storage / one(db, "materials", key)["filename"]
    require(path.is_file(), "素材文件已丢失", 404)
    return path


@lru_cache(12)
def poster(topic):
    image = Image.new("RGB", (900, 1200))
    draw = ImageDraw.Draw(image)
    for y in range(1200):
        t = min(y / 790, 1)
        draw.line(
            (0, y, 900, y),
            fill=tuple(
                int(a + (b - a) * t) for a, b in zip((100, 137, 175), (255, 192, 148))
            ),
        )
    draw.ellipse((530, 465, 770, 705), fill="#fff1c2")
    for i, color in enumerate(["#af7b86", "#775977", "#44446a", "#1b2843"]):
        import math

        ridge = [
            (
                x,
                680
                + 119 * i
                + 90 * math.sin(x / 205 + 2 * i)
                + 20 * math.sin(x / 49 + i)
                + 6 * math.cos(x / 7),
            )
            for x in range(901)
        ]
        draw.polygon([(0, 1200), *ridge, (900, 1200)], fill=color)
    size = min(98, 700 // max(7, math.ceil(len(topic) / 5)))
    font = ImageFont.truetype("msyhbd.ttc", size)
    width = 730 // size
    for i in range(0, len(topic), width):
        draw.text(
            (65, 85 + i // width * (size + 15)),
            topic[i : i + width],
            font=font,
            fill="white",
        )
    out = BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def removeImage(key):
    with transaction() as db:
        image = file(db, key)
        require(
            not rows(
                db,
                "SELECT 1 FROM versions WHERE instr(payload,:id)>0 UNION SELECT 1 FROM schedules WHERE instr(payload,:id)>0 UNION SELECT 1 FROM ai_jobs WHERE state IN ('待创作','创作中') AND instr(brief,:id)>0",
                id=key,
            ),
            "素材已有稿件或计划引用",
            409,
        )
        db.execute(text("DELETE FROM materials WHERE id=:id"), {"id": key})
    image.unlink(missing_ok=True)


def entry(item):
    with transaction() as db:
        item.id = item.id or uid()
        db.execute(
            text("INSERT OR REPLACE INTO catalog VALUES(:id,:kind,:name,:body)"),
            item.model_dump(),
        )


def delete(key):
    with transaction() as db:
        db.execute(text("DELETE FROM catalog WHERE id=:id"), {"id": key})


def materials(db):
    return rows(db, "SELECT * FROM materials ORDER BY rowid DESC")


def entries(db):
    return rows(db, "SELECT * FROM catalog ORDER BY rowid DESC")

