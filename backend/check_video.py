import os
import tempfile
from pathlib import Path


def run():
    with tempfile.TemporaryDirectory() as td:
        os.environ["SHIGUANG_HOME"] = td
        import zipfile

        import backup
        import video
        from core import engine, storage
        from fastapi import UploadFile
        from migrate import migrate

        migrate()
        path = Path(td) / "example.mp4"
        video.ff(
            [
                "-f",
                "lavfi",
                "-i",
                "color=c=navy:s=640x360:r=24:d=3",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:duration=3",
                "-c:v",
                "libx264",
                "-c:a",
                "aac",
                str(path),
            ],
            td,
            30,
        )
        with path.open("rb") as f:
            key = video.upload(UploadFile(f, filename="门店.mp4"))
        from io import BytesIO

        import catalog
        from core import transaction
        from PIL import Image

        music = Path(td) / "track.wav"
        video.ff(
            ["-f", "lavfi", "-i", "sine=frequency=880:duration=0.4", str(music)], td, 30
        )
        with music.open("rb") as f:
            track = video.upload_track(UploadFile(f, filename="配乐.wav"))
        with transaction() as db:
            image = catalog.upload(db, "test.png", catalog.poster("图片"))
        for vertical in [False, True]:
            for source in ["", image]:
                cover = video.cover_image(
                    video.Poster(
                        clip=key,
                        vertical=vertical,
                        cover=video.Cover(time=0.3, title="门店封面", image=source),
                    )
                )
                with Image.open(BytesIO(cover.body)) as poster:
                    assert poster.size == ((1080, 1920) if vertical else (640, 360))

            video.submit(
                video.Edit(
                    clip=key,
                    music=track,
                    start=0.5,
                    end=2.5,
                    vertical=vertical,
                    captions=[
                        video.Caption(
                            animation="fade" if vertical else "rise",
                            text="门店 100% : 测试",
                            start=0,
                            end=1,
                            color="#FFFF00",
                            size=56,
                        )
                    ],
                )
            )
            video.tick()
            row = video.library()["jobs"][0]
            assert row["state"] == "已完成", row
            output = storage / row["filename"]
            log = video.ff(["-i", str(output), "-f", "null", "-"], td, 30)
            assert (
                "Audio: aac" in log
                and "00:00:02" in log
                and ("1080x1920" if vertical else "640x360") in log
            )
            from PIL import Image, ImageChops

            for i in [0, 1]:
                video.ff(
                    [
                        "-ss",
                        str(i + 0.5),
                        "-i",
                        str(output),
                        "-frames:v",
                        "1",
                        f"{i}.png",
                    ],
                    td,
                    30,
                )
            with (
                Image.open(Path(td) / "0.png") as a,
                Image.open(Path(td) / "1.png") as b,
            ):
                assert ImageChops.difference(a, b).getextrema()[0][1] > 150
        template = video.Template(
            name="门店", settings=video.Edit.model_validate(row["settings"])
        )
        template.id = video.save_template(template)
        assert video.save_template(template) == template.id
        assert len(video.library()["templates"]) == 1
        video.delete_template(template.id)
        assert not video.library()["templates"]
        with zipfile.ZipFile(backup.backup()) as archive:
            assert len(archive.namelist()) == 7
        try:
            check_music(video, backup, Path(td), UploadFile, key)
        finally:
            engine.dispose()
        print("video OK")


def check_music(video, backup, folder, upload, original):
    from array import array
    import subprocess

    def samples(path):
        return array(
            "h",
            subprocess.check_output(
                [
                    video.imageio_ffmpeg.get_ffmpeg_exe(),
                    "-loglevel",
                    "error",
                    "-i",
                    str(path),
                    "-ac",
                    "1",
                    "-ar",
                    "8000",
                    "-f",
                    "s16le",
                    "-",
                ]
            ),
        )

    def tone(data, second, expected):
        part = data[int(second * 8000) : int(second * 8000) + 4000]
        assert len(part) == 4000
        if not expected:
            assert max(map(abs, part)) < 30
            return
        hz = 2 * sum(a < 0 <= b for a, b in zip(part, part[1:]))
        assert abs(hz - expected) < 10, (second, hz)

    silent = folder / "silent.mp4"
    video.ff(
        [
            "-f",
            "lavfi",
            "-i",
            "color=s=160x90:r=10:d=20",
            "-c:v",
            "libx264",
            str(silent),
        ],
        folder,
        30,
    )
    with silent.open("rb") as f:
        clip = video.upload(upload(f, filename=silent.name))
    song = folder / "markers.wav"
    video.ff(
        [
            "-f",
            "lavfi",
            "-i",
            "sine=f=220:d=45",
            "-f",
            "lavfi",
            "-i",
            "sine=f=880:d=16",
            "-f",
            "lavfi",
            "-i",
            "sine=f=660:d=2",
            "-filter_complex",
            "concat=n=3:v=0:a=1",
            str(song),
        ],
        folder,
        30,
    )
    with song.open("rb") as f:
        music = video.upload_track(upload(f, filename=song.name))
    edit = video.Edit(
        clip=clip,
        start=0,
        end=20,
        captions=[],
        music=music,
        music_at=3,
        music_start=45,
        music_end=62,
        music_loop=False,
        fade_in=0.1,
        fade_out=0.2,
    )

    def export():
        video.submit(edit)
        video.tick()
        row = video.library()["jobs"][0]
        assert row["state"] == "已完成", row
        return samples(video.storage / row["filename"])

    data = export()
    assert abs(len(data) - 160000) < 300
    tone(data, 2.4, 0)
    tone(data, 3.2, 880)
    tone(data, 19.1, 660)
    video.save_template(video.Template(name="音轨", settings=edit))
    saved = backup.backup()
    video.delete_template(video.library()["templates"][0]["id"])
    backup.restore(saved)
    assert video.library()["templates"][0]["settings"] == edit.model_dump(
        exclude={"clip", "post_body", "post_topics"}
    )
    edit.clip = original
    edit.end = 3
    edit.music_at = 0.5
    edit.music_end = 46
    edit.volume = 0
    data = export()
    tone(data, 0.7, 880)
    tone(data, 2, 0)
    edit.volume = 100
    tone(export(), 2, 440)
    edit.music_loop = True
    edit.volume = 0
    tone(export(), 2.1, 880)
    edit.volume = 100
    edit.music_muted = True
    tone(export(), 1, 440)
    edit.music = ""
    tone(export(), 1, 440)


if __name__ == "__main__":
    run()
