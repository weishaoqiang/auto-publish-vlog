"""生成接口仅接收素材事实，后续模型通过注册表接入。"""

from typing import Protocol

from core import require
from pydantic import BaseModel, ConfigDict, Field


class Draft(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    topic: str = Field(min_length=1, max_length=60)
    facts: str = Field(default="", max_length=4000)
    style: str = "日常分享"
    title: str = ""
    body: str = ""
    images: list[str] = Field(default_factory=list, max_length=9)
    template: str = ""
    provider: str = "本地模板"


class Generator(Protocol):
    def generate(self, draft: Draft) -> Draft: ...


class LocalTemplate:
    def generate(self, draft):
        topic = draft.topic
        lines = [line.strip() for line in draft.facts.splitlines() if line.strip()]
        points = "\n".join("· " + line for line in lines)
        tag = "#" + "".join(topic.split())
        title, opening, ending = {
            "活动邀约": (
                "一份邀请｜",
                "一起参加「" + topic + "」吧！",
                "期待与你见面！",
            ),
            "简洁介绍": ("", topic, ""),
            "日常分享": (
                "今日分享｜",
                "今天想和你分享「" + topic + "」。",
                "哪一点最吸引你？",
            ),
        }.get(draft.style, ("", topic, ""))
        body = "\n\n".join(filter(None, [opening, points, ending, tag]))
        if draft.template:
            body = draft.template.replace("{主题}", topic).replace(
                "{亮点}", draft.facts
            )
        return draft.model_copy(update={"title": title + topic, "body": body})


providers = {"本地模板": LocalTemplate()}


def generate(draft):
    require(draft.provider in providers, "生成服务未配置")
    return providers[draft.provider].generate(draft)
