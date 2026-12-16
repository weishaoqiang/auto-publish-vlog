"""Offline checks for text-only generation, review and failure handling."""

import subprocess
from unittest.mock import patch

import video_copy as vc
from core import BusinessError


def run():
    line = vc.Line(start=0, end=3, position="bottom", text="开门迎客")
    brief = vc.Brief(
        duration=10,
        banned="第一，最低",
        business="街角花店",
        shots="推门进店",
        rules="语气轻松",
        template=[line],
        vertical=True,
    )
    draft = vc.Copy(
        captions=[line], title="花店的一天", body="今天挑哪一束？", topics=["#花店"]
    )
    with patch.object(
        vc.model_adapter.provider, "generate", return_value=draft
    ) as mock:
        assert vc.generate(brief)["issues"] == []
        prompt, paths, web, schema = mock.call_args.args
        assert not paths and not web and schema is vc.Copy
        assert all(
            word in prompt
            for word in ("街角花店", "推门进店", "开门迎客", "10.0", "第一", "语气轻松")
        )
        mock.side_effect = subprocess.TimeoutExpired("codex", 300)
        try:
            vc.generate(brief)
        except BusinessError as exc:
            assert "超时" in str(exc)
        else:
            raise AssertionError("Timeout was not reported")
    draft.captions.append(line.model_copy(update={"position": "top"}))
    assert not vc.review(draft, brief)
    draft.captions[1].position = "bottom"
    draft.captions[1].end = 11
    draft.captions[1].text = "第一" * 41
    draft.title = "最低"
    draft.body = "字" * 201
    draft.topics = ["无井号"]
    errors = " ".join(vc.review(draft, brief))
    assert all(
        t in errors for t in ("重叠", "超出", "80", "第一", "最低", "200", "话题")
    )
    print("video copy OK")


if __name__ == "__main__":
    run()
