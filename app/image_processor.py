from __future__ import annotations

import io
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from PIL import Image, ImageOps, UnidentifiedImageError

from app.presets import Preset


SUPPORTED_FORMATS = {"jpeg", "jpg", "png", "webp"}
OUTPUT_EXTENSIONS = {"jpeg": "jpg", "jpg": "jpg", "png": "png", "webp": "webp"}
MAX_SOURCE_PIXELS = 80_000_000

Image.MAX_IMAGE_PIXELS = MAX_SOURCE_PIXELS


@dataclass(frozen=True)
class ConversionOptions:
    format: str = "jpeg"
    quality: int = 88
    fit: str = "crop"
    background: tuple[int, int, int] = (255, 255, 255)


@dataclass(frozen=True)
class ConversionResult:
    filename: str
    data: bytes
    width: int
    height: int
    format: str


def convert_image(
    source: BinaryIO,
    original_name: str,
    preset: Preset,
    options: ConversionOptions,
) -> ConversionResult:
    output_format = _normalize_format(options.format)
    quality = _clamp_quality(options.quality)

    try:
        with Image.open(source) as image:
            _ensure_safe_image_size(image, original_name)
            preserve_alpha = output_format in {"png", "webp"}
            prepared = _prepare_image(image, options.background, preserve_alpha)
            resized = _resize(
                prepared,
                (preset.width, preset.height),
                _normalize_fit(preset.fit or options.fit),
                options.background,
                preserve_alpha,
            )
    except UnidentifiedImageError as exc:
        raise ValueError(f"{original_name} は対応していない画像形式です。") from exc
    except Image.DecompressionBombError as exc:
        raise ValueError(f"{original_name} は画像サイズが大きすぎます。") from exc
    except OSError as exc:
        raise ValueError(f"{original_name} を読み込めませんでした。画像が壊れている可能性があります。") from exc

    data = _encode(resized, output_format, quality)
    filename = build_output_filename(original_name, preset.id, output_format)

    return ConversionResult(
        filename=filename,
        data=data,
        width=resized.width,
        height=resized.height,
        format=output_format,
    )


def build_output_filename(original_name: str, preset_id: str, output_format: str) -> str:
    stem = Path(original_name).stem or "image"
    safe_stem = _safe_filename(stem)
    safe_preset = _safe_filename(preset_id)
    extension = OUTPUT_EXTENSIONS[_normalize_format(output_format)]
    return f"{safe_stem}_{safe_preset}.{extension}"


def _ensure_safe_image_size(image: Image.Image, original_name: str) -> None:
    pixel_count = image.width * image.height
    if pixel_count > MAX_SOURCE_PIXELS:
        raise ValueError(
            f"{original_name} は {image.width}x{image.height} で大きすぎます。"
            " 8000万画素以下の画像にしてください。"
        )


def _prepare_image(
    image: Image.Image,
    background: tuple[int, int, int],
    preserve_alpha: bool,
) -> Image.Image:
    image = ImageOps.exif_transpose(image)

    if image.mode in {"RGBA", "LA"} or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        if preserve_alpha:
            return rgba

        canvas = Image.new("RGBA", rgba.size, (*background, 255))
        canvas.alpha_composite(rgba)
        return canvas.convert("RGB")

    if image.mode in {"I;16", "I;16B", "I;16L", "I"}:
        return ImageOps.autocontrast(image.convert("I")).convert("RGB")

    if image.mode != "RGB":
        return image.convert("RGB")

    return image.copy()


def _resize(
    image: Image.Image,
    size: tuple[int, int],
    fit: str,
    background: tuple[int, int, int],
    preserve_alpha: bool,
) -> Image.Image:
    if fit == "preserve":
        if image.width <= size[0] and image.height <= size[1]:
            return image.copy()
        return ImageOps.contain(image, size, method=Image.Resampling.LANCZOS)

    if fit == "stretch":
        return image.resize(size, resample=Image.Resampling.LANCZOS)

    if fit == "contain":
        contained = ImageOps.contain(image, size, method=Image.Resampling.LANCZOS)
        if preserve_alpha and contained.mode == "RGBA":
            canvas = Image.new("RGBA", size, (*background, 0))
        else:
            canvas = Image.new("RGB", size, background)

        left = (size[0] - contained.width) // 2
        top = (size[1] - contained.height) // 2
        if contained.mode == "RGBA":
            canvas.paste(contained, (left, top), contained)
        else:
            canvas.paste(contained, (left, top))
        return canvas

    return ImageOps.fit(
        image,
        size,
        method=Image.Resampling.LANCZOS,
        centering=(0.5, 0.5),
    )


def _encode(image: Image.Image, output_format: str, quality: int) -> bytes:
    buffer = io.BytesIO()
    save_format = "JPEG" if output_format in {"jpeg", "jpg"} else output_format.upper()
    image_to_save = _flatten_alpha(image) if save_format == "JPEG" else image

    save_kwargs: dict[str, object] = {"format": save_format}
    if save_format == "JPEG":
        save_kwargs.update(
            quality=quality,
            optimize=True,
            progressive=True,
            subsampling="4:2:0",
        )
    elif save_format == "WEBP":
        save_kwargs.update(quality=quality, method=6)
    elif save_format == "PNG":
        save_kwargs.update(optimize=True, compress_level=9)

    image_to_save.save(buffer, **save_kwargs)
    return buffer.getvalue()


def _flatten_alpha(image: Image.Image, background: tuple[int, int, int] = (255, 255, 255)) -> Image.Image:
    if image.mode in {"RGBA", "LA"}:
        rgba = image.convert("RGBA")
        canvas = Image.new("RGBA", rgba.size, (*background, 255))
        canvas.alpha_composite(rgba)
        return canvas.convert("RGB")

    if image.mode != "RGB":
        return image.convert("RGB")

    return image


def _normalize_format(output_format: str) -> str:
    normalized = output_format.lower().strip()
    if normalized not in SUPPORTED_FORMATS:
        raise ValueError(f"Unsupported output format: {output_format}")
    return "jpeg" if normalized == "jpg" else normalized


def _normalize_fit(fit: str) -> str:
    normalized = fit.lower().strip()
    aliases = {
        "cover": "crop",
        "crop": "crop",
        "contain": "contain",
        "pad": "contain",
        "preserve": "preserve",
        "keep_ratio": "preserve",
        "stretch": "stretch",
    }
    if normalized not in aliases:
        raise ValueError(f"Unsupported fit method: {fit}")
    return aliases[normalized]


def _clamp_quality(quality: int) -> int:
    return max(40, min(100, int(quality)))


def _safe_filename(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value)
    normalized = re.sub(r"[^\w.-]+", "_", normalized, flags=re.ASCII)
    normalized = normalized.strip("._-")
    return normalized or "image"
