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
        engine.dispose()
        print("video OK")


if __name__ == "__main__":
    run()
