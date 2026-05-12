from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Preset:
    id: str
    platform: str
    label: str
    width: int
    height: int
    description: str
    category: str
    fit: str
    recommended: bool = False

    @property
    def slug(self) -> str:
        return self.id.replace("_", "-")

    @property
    def size_label(self) -> str:
        if self.fit == "preserve":
            return f"長辺最大 {max(self.width, self.height)}px"
        return f"{self.width} x {self.height}"

    def as_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "platform": self.platform,
            "label": self.label,
            "width": self.width,
            "height": self.height,
            "description": self.description,
            "category": self.category,
            "fit": self.fit,
            "recommended": self.recommended,
        }


PRESETS: tuple[Preset, ...] = (
    Preset(
        id="light_keep_ratio_2048",
        platform="展示会",
        label="縦横比そのまま 軽量化",
        width=2048,
        height=2048,
        description="写真の形を変えず、長辺だけ2048pxまで縮小",
        category="1. 縦横比そのまま軽量化",
        fit="preserve",
        recommended=True,
    ),
    Preset(
        id="light_keep_ratio_1280",
        platform="展示会",
        label="縦横比そのまま さらに軽量",
        width=1280,
        height=1280,
        description="Web掲載やメール添付向けに長辺1280pxまで縮小",
        category="1. 縦横比そのまま軽量化",
        fit="preserve",
    ),
    Preset(
        id="stretch_landscape_1600x900",
        platform="展示会",
        label="横長に変形",
        width=1600,
        height=900,
        description="展示会告知バナーやX投稿向けの16:9",
        category="2. 縦横比も変える",
        fit="stretch",
        recommended=True,
    ),
    Preset(
        id="stretch_portrait_1080x1350",
        platform="展示会",
        label="縦長に変形",
        width=1080,
        height=1350,
        description="Instagramフィードで大きく見せる4:5",
        category="2. 縦横比も変える",
        fit="stretch",
    ),
    Preset(
        id="stretch_story_1080x1920",
        platform="展示会",
        label="縦画面に変形",
        width=1080,
        height=1920,
        description="ストーリーやリール表紙向けの9:16",
        category="2. 縦横比も変える",
        fit="stretch",
    ),
    Preset(
        id="square_crop_1080",
        platform="展示会",
        label="正方形にトリミング",
        width=1080,
        height=1080,
        description="SNS投稿で使いやすい定番の正方形",
        category="3. 正方形にトリミング",
        fit="crop",
        recommended=True,
    ),
    Preset(
        id="square_crop_1200",
        platform="展示会",
        label="高め画質の正方形",
        width=1200,
        height=1200,
        description="LinkedInや資料転用にも使いやすい正方形",
        category="3. 正方形にトリミング",
        fit="crop",
    ),
)


def grouped_presets() -> list[tuple[str, tuple[Preset, ...]]]:
    groups: dict[str, list[Preset]] = {}
    for preset in PRESETS:
        groups.setdefault(preset.category, []).append(preset)

    return [(category, tuple(items)) for category, items in groups.items()]


def get_preset(preset_id: str) -> Preset:
    for preset in PRESETS:
        if preset.id == preset_id:
            return preset
    raise ValueError(f"Unknown preset: {preset_id}")
