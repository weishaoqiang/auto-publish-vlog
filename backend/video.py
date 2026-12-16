"""Local video sources and non-destructive MP4 rendering."""

import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Literal

import imageio_ffmpeg
from core import (
    BusinessError,
    engine,
    now,
    one,
    require,
    rows,
    storage,
    transaction,
    uid,
)
from fastapi import APIRouter, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/v1/video")
limit = 512 * 1024**2


class Cover(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    time: float = Field(default=0, ge=0)
    title: str = Field(default="", max_length=40)
    color: str = Field(default="#ffffff", pattern=r"^#[0-9a-fA-F]{6}$")
    position: Literal["top", "middle", "bottom"] = "middle"
    size: int = Field(default=76, ge=24, le=120)
    image: str = ""


class Caption(BaseModel):
    animation: Literal["none", "fade", "rise"] = "none"
    model_config = ConfigDict(str_strip_whitespace=True, allow_inf_nan=False)
    text: str = Field(min_length=1, max_length=80)
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    position: Literal["top", "middle", "bottom"] = "bottom"
    color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    size: int = Field(ge=24, le=96)


class Edit(BaseModel):
    post_body: str = Field(default="", max_length=1000)
    post_topics: str = Field(default="", max_length=1000)
    music: str = ""
    music_volume: int = Field(default=20, ge=0, le=100)
    music_start: float = Field(default=0, ge=0, le=900)
    music_end: float | None = Field(default=None, gt=0, le=900)
    music_at: float = Field(default=0, ge=0, le=900)
    music_loop: bool = True
    music_muted: bool = False
    fade_in: float = Field(default=0, ge=0, le=900)
    fade_out: float | None = Field(default=None, ge=0, le=900)
    cover: Cover = Field(default_factory=Cover)
    model_config = ConfigDict(allow_inf_nan=False)
    clip: str
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    vertical: bool = False
    volume: int = Field(default=100, ge=0, le=100)
    captions: list[Caption] = Field(max_length=12)


def ff(args, cwd, timeout):
    proc = subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-nostdin",
            "-hide_banner",
            "-nostats",
            "-y",
            *args,
        ],
        cwd=cwd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=timeout,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    require(proc.returncode == 0, "处理失败，请检查视频编码、文件完整性和磁盘空间")
    return proc.stderr.decode(errors="replace")


def source(path):
    return ["-protocol_whitelist", "file", "-f", "mov", "-i", str(path)]


@router.post("/clips")
def upload(file: UploadFile):
    name = Path(file.filename or "").name
    ext = Path(name).suffix.lower()
    require(ext in (".mp4", ".mov", ".m4v"), "请选择 MP4、MOV 或 M4V 文件")
    key = uid()
    path = storage / (key + ext)
    thumb = storage / (key + ".jpg")
    try:
        with path.open("xb") as handle:
            while chunk := file.file.read(1024**2):
                require(handle.tell() + len(chunk) <= limit, "单段视频不能超过 512 MB")
                handle.write(chunk)
        log = ff(
            [
                *source(path),
                "-map",
                "0:V:0",
                "-frames:v",
                "1",
                "-vf",
                "showinfo,scale=360:-2",
                "-q:v",
                "3",
                str(thumb),
            ],
            storage,
            60,
        )
        duration = re.search(r"Duration: (\d+):(\d+):([\d.]+)", log)
        size = re.search(r"showinfo[^\n]*? s:(\d+)x(\d+)", log)
        require(duration and size and thumb.exists(), "无法识别视频时长或画面")
        h, m, s = map(float, duration.groups())
        seconds = h * 3600 + m * 60 + s
        require(0.1 <= seconds <= 900, "请使用 0.1 秒到 15 分钟的短视频")
        with transaction() as db:
            db.execute(
                text(
                    "INSERT INTO clips VALUES(:id,:name,:filename,:thumb,:duration,:width,:height,:bytes,:created)"
                ),
                {
                    "id": key,
                    "name": name,
                    "filename": path.name,
                    "thumb": thumb.name,
                    "duration": seconds,
                    "width": int(size[1]),
                    "height": int(size[2]),
                    "bytes": path.stat().st_size,
                    "created": now(),
                },
            )
        return key
    except (OSError, subprocess.TimeoutExpired) as err:
        raise BusinessError("读取视频失败，请检查磁盘或缩短视频") from err
    finally:
        with Session(engine) as db:
            if not rows(db, "SELECT id FROM clips WHERE id=:key", key=key):
                path.unlink(missing_ok=True)
                thumb.unlink(missing_ok=True)


@router.get("")
def library():
    with Session(engine) as db:
        jobs = rows(db, "SELECT * FROM renders ORDER BY rowid DESC")
        for j in jobs:
            j["settings"] = json.loads(j["settings"])
        templates = rows(db, "SELECT * FROM video_templates ORDER BY rowid DESC")
        for entry in templates:
            entry["settings"] = json.loads(entry["settings"])
        return {
            "templates": templates,
            "tracks": rows(db, "SELECT id,name FROM tracks ORDER BY rowid DESC"),
            "clips": rows(db, "SELECT * FROM clips ORDER BY rowid DESC"),
            "jobs": jobs,
        }


@router.get("/file/{kind}/{key}")
def media(
    kind: Literal["original", "thumb", "result"], key: str, download: bool = False
):
    with Session(engine) as db:
        row = one(db, "renders" if kind == "result" else "clips", key)
        name = row["thumb" if kind == "thumb" else "filename"]
        require(name and (storage / name).is_file(), "文件尚未生成或已丢失", 404)
        return FileResponse(
            storage / name,
            filename=("拾光-" + key[:8] + ".mp4")
            if download and kind == "result"
            else None,
        )


def music_range(item, path):
    info = ff([*source(path), "-t", "0", "-f", "null", "-"], storage, 30)
    match = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info)
    require(match, "无法读取配乐长度")
    h, m, s = map(float, match.groups())
    length = h * 3600 + m * 60 + s
    end = item.music_end or length
    require(
        end <= length + 0.025 and min(end, length) > item.music_start + 0.001,
        "请检查原曲选段起止时间",
    )
    room = item.end - item.start - item.music_at
    require(room >= 0.001, "配乐入场时间必须早于成片结束")
    segment = min(end, length) - item.music_start
    span = room if item.music_loop else min(room, segment)
    return segment, span


@router.post("/renders")
def submit(item: Edit):
    with transaction() as db:
        clip = one(db, "clips", item.clip)
        require(
            item.start + 0.099 <= item.end <= clip["duration"] + 0.001,
            "请检查裁剪范围，至少保留 0.1 秒",
        )
        if item.music:
            music_range(item, storage / one(db, "tracks", item.music)["filename"])
        for idx, c in enumerate(item.captions):
            require(
                not any(
                    other.position == c.position
                    and other.start < c.end
                    and c.start < other.end
                    for other in item.captions[:idx]
                ),
                "同一位置的文字时间不能重叠",
            )
            require(
                c.start < c.end <= item.end - item.start + 0.001,
                "文字时间按裁剪后的成片计算，不能超出成片时长",
            )
        key = uid()
        db.execute(
            text(
                "INSERT INTO renders(id,clip,settings,state,created) VALUES(:id,:clip,:settings,'排队中',:t)"
            ),
            {
                "id": key,
                "clip": item.clip,
                "settings": item.model_dump_json(),
                "t": now(),
            },
        )
        return key


def layout(width, height, vertical):
    if vertical:
        w, h = 1080, 1920
        filters = "[0:V:0]split[bg][fg];[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:2[b];[fg]scale=1080:1920:force_original_aspect_ratio=decrease[f];[b][f]overlay=(W-w)/2:(H-h)/2"
    else:
        factor = min(1, 1920 / max(width, height))
        w, h = [max(2, int(k * factor) // 2 * 2) for k in (width, height)]
        filters = f"[0:V:0]scale={w}:{h}"
    filters += ",setsar=1,setpts=PTS-STARTPTS"
    return w, h, filters


def render(clip, item, dest):
    with tempfile.TemporaryDirectory(dir=storage) as tmp:
        folder = Path(tmp)
        w, h, filters = layout(clip["width"], clip["height"], item.vertical)
        for i, c in enumerate(item.captions):
            size = max(10, round(c.size * w / 1080))
            lines = []
            count = max(1, int(w * 0.89 / size))
            for line in c.text.splitlines():
                lines.extend(line[n : n + count] for n in range(0, len(line), count))
            require(
                len(lines) * size * 1.3 < h * 0.65, "文字过长，请缩小字号或分成多段"
            )
            (folder / f"line{i}.txt").write_text("\n".join(lines), encoding="utf8")
            y = {"top": "h*0.10", "middle": "(h-text_h)/2", "bottom": "h*0.84-text_h"}[
                c.position
            ]
            fade = min(0.4, (c.end - c.start) / 3)
            alpha = "1"
            if c.animation == "fade":
                alpha = f"clip(min(t-{c.start},{c.end}-t)/{fade},0,1)"
            if c.animation == "rise":
                y += f"+h*0.09*pow(clip(1-(t-{c.start})/{fade},0,1),2)"
            filters += f",drawtext=fontfile='C\\:/Windows/Fonts/msyhbd.ttc':textfile=line{i}.txt:expansion=none:fontsize={size}:fontcolor=0x{c.color[1:]}:borderw={max(1, size // 16)}:bordercolor=black@0.85:x=(w-text_w)/2:y='{y}':alpha='{alpha}':enable='gte(t,{c.start})*lt(t,{c.end})'"
        out = folder / "out.mp4"
        inputs = []
        filters += "[v]"
        audio = ["-map", "0:a:0?", "-af", f"volume={item.volume / 100}"]
        if item.music and not item.music_muted and item.music_volume:
            with Session(engine) as db:
                track = storage / one(db, "tracks", item.music)["filename"]
            inputs = source(track)
            segment, span = music_range(item, track)
            info = ff(
                [*source(storage / clip["filename"]), "-t", "0", "-f", "null", "-"],
                folder,
                30,
            )
            duration = item.end - item.start
            attack = min(item.fade_in, span)
            release = min(
                item.fade_out if item.fade_out is not None else min(0.5, span / 3),
                span - attack,
            )
            samples = round(segment * 44100)
            filters += f";[1:a:0]atrim=start_sample={round(item.music_start * 44100)},asetpts=PTS-STARTPTS,apad=whole_len={samples},atrim=end_sample={samples}"
            if item.music_loop and segment < span:
                filters += f",aloop=loop=-1:size={samples}"
            filters += f",atrim=end_sample={round(span * 44100)},asetpts=N/SR/TB,volume={item.music_volume / 100}"
            if attack:
                filters += f",afade=t=in:ns={round(attack * 44100) or 1}"
            if release:
                filters += f",afade=t=out:ss={round((span - release) * 44100)}:ns={round(release * 44100) or 1}"
            filters += f",adelay={round(item.music_at * 1000)}:all=1,apad=whole_len={round(duration * 44100)},asetpts=N/SR/TB[bgm]"
            name = "[bgm]"
            if re.search(r"Stream #0:\d+[^\n]*: Audio:", info) and item.volume:
                filters += f";[0:a:0]asetpts=PTS-STARTPTS,volume={item.volume / 100}[orig];[bgm][orig]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.96:level=0[mix]"
                name = "[mix]"
            audio = ["-map", name]
        ff(
            [
                "-ss",
                str(item.start),
                *source(storage / clip["filename"]),
                *inputs,
                "-t",
                str(round(item.end - item.start, 3)),
                "-filter_complex",
                filters,
                "-map",
                "[v]",
                *audio,
                "-c:a",
                "aac",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-threads",
                "4",
                "-crf",
                "20",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(out),
            ],
            folder,
            1800,
        )
        out.replace(dest)


def tick():
    with transaction() as db:
        db.execute(
            text(
                "UPDATE renders SET state='失败',message='渲染中断，请重试' WHERE state='渲染中' AND started<:t"
            ),
            {"t": now() - 1860},
        )
        jobs = rows(
            db, "SELECT * FROM renders WHERE state='排队中' ORDER BY rowid LIMIT 1"
        )
        if not jobs:
            return
        job = jobs[0]
        clip = one(db, "clips", job["clip"])
        db.execute(
            text("UPDATE renders SET state='渲染中',started=:t WHERE id=:id"),
            {"t": now(), "id": job["id"]},
        )
    dest = storage / (job["id"] + ".mp4")
    try:
        render(clip, Edit.model_validate_json(job["settings"]), dest)
        state, msg, name = "已完成", "", dest.name
    except (OSError, ValueError, BusinessError, subprocess.SubprocessError) as exc:
        state, msg, name = (
            "失败",
            str(exc)
            if isinstance(exc, BusinessError)
            else "本地渲染失败或超时，请检查素材后重试",
            None,
        )
    with transaction() as db:
        db.execute(
            text("UPDATE renders SET state=:s,message=:m,filename=:f WHERE id=:id"),
            {"s": state, "m": msg, "f": name, "id": job["id"]},
        )


@router.post("/tracks")
def upload_track(file: UploadFile):
    name = Path(file.filename or "").name
    ext = Path(name).suffix.lower()
    formats = {".mp3": "mp3", ".wav": "wav", ".m4a": "mov", ".aac": "aac"}
    require(ext in formats, "请选择 MP3、WAV、M4A 或 AAC 音频")
    key = uid()
    dest = storage / (key + ".m4a")
    try:
        with tempfile.TemporaryDirectory(dir=storage) as tmp:
            incoming = Path(tmp) / ("input" + ext)
            with incoming.open("wb") as out:
                while chunk := file.file.read(1024**2):
                    require(
                        out.tell() + len(chunk) <= 50 * 1024**2, "音频不能超过 50 MB"
                    )
                    out.write(chunk)
            ff(
                [
                    "-protocol_whitelist",
                    "file",
                    "-f",
                    formats[ext],
                    "-i",
                    str(incoming),
                    "-map",
                    "0:a:0",
                    "-t",
                    "900",
                    "-vn",
                    "-ac",
                    "2",
                    "-ar",
                    "44100",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "192k",
                    "-map_metadata",
                    "-1",
                    "track.m4a",
                ],
                tmp,
                120,
            )
            (Path(tmp) / "track.m4a").replace(dest)
        with transaction() as db:
            db.execute(
                text("INSERT INTO tracks VALUES(:id,:name,:file)"),
                {"id": key, "name": name, "file": dest.name},
            )
        return key
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise BusinessError("音乐处理失败，请检查文件") from exc


@router.get("/tracks/{key}")
def play_track(key: str):
    with Session(engine) as db:
        return FileResponse(
            storage / one(db, "tracks", key)["filename"], media_type="audio/mp4"
        )


class Template(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=40)
    settings: Edit
    id: str | None = None


@router.post("/templates")
def save_template(data: Template):
    item = data.settings
    require(
        item.end > item.start
        and all(
            c.start < c.end <= item.end - item.start + 0.001 for c in item.captions
        ),
        "请先检查模板的裁剪与文字时间",
    )
    key = data.id or uid()
    with transaction() as db:
        if item.music:
            music_range(item, storage / one(db, "tracks", item.music)["filename"])
        if data.id:
            one(db, "video_templates", key)
        require(
            not rows(
                db,
                "SELECT id FROM video_templates WHERE name=:name AND id!=:id",
                name=data.name,
                id=key,
            ),
            "名称已存在，请换个名称或更新原模板",
        )
        db.execute(
            text(
                "INSERT INTO video_templates VALUES(:id,:name,:settings) ON CONFLICT(id) DO UPDATE SET name=:name,settings=:settings"
            ),
            {
                "id": key,
                "name": data.name,
                "settings": item.model_dump_json(
                    exclude={"clip", "post_body", "post_topics"}
                ),
            },
        )
    return key


@router.delete("/templates/{key}")
def delete_template(key: str):
    with transaction() as db:
        db.execute(text("DELETE FROM video_templates WHERE id=:id"), {"id": key})


class Poster(BaseModel):
    clip: str
    vertical: bool
    cover: Cover


@router.post("/cover")
def cover_image(item: Poster):
    import catalog

    cover = item.cover
    with Session(engine) as db:
        clip = one(db, "clips", item.clip)
        if cover.image:
            image = catalog.file(db, cover.image)
            src = [
                "-protocol_whitelist",
                "file",
                "-f",
                "image2",
                "-pattern_type",
                "none",
                "-i",
                str(image),
            ]
        else:
            require(cover.time < clip["duration"], "封面时间超出原片范围")
            src = ["-ss", str(cover.time), *source(storage / clip["filename"])]
    w, h, filters = layout(clip["width"], clip["height"], item.vertical)
    if cover.image and not item.vertical:
        filters = f"[0:V:0]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1"
    with tempfile.TemporaryDirectory(dir=storage) as tmp:
        folder = Path(tmp)
        if cover.title.strip():
            size = max(10, round(cover.size * w / 1080))
            count = max(1, int(w * 0.86 / size))
            title = cover.title.strip()
            lines = [title[n : n + count] for n in range(0, len(title), count)]
            require(len(lines) * size * 1.35 < h * 0.8, "封面标题过长，请缩小字号")
            (folder / "title.txt").write_text("\n".join(lines), encoding="utf8")
            y = {"top": "h*0.1", "middle": "(h-text_h)/2", "bottom": "h*0.9-text_h"}[
                cover.position
            ]
            filters += f",drawtext=fontfile='C\\:/Windows/Fonts/msyhbd.ttc':textfile=title.txt:expansion=none:fontcolor=0x{cover.color[1:]}:fontsize={size}:borderw={max(1, size // 16)}:bordercolor=black@0.8:x=(w-text_w)/2:y={y}"
        ff(
            [
                *src,
                "-filter_complex",
                filters + "[v]",
                "-map",
                "[v]",
                "-frames:v",
                "1",
                "-q:v",
                "2",
                "cover.jpg",
            ],
            folder,
            60,
        )
        out = folder / "cover.jpg"
        require(out.is_file(), "该时间点没有画面，请向前移动一点")
        return Response(content=out.read_bytes(), media_type="image/jpeg")
