from __future__ import annotations

import io
import zipfile

from PIL import Image

from app.image_processor import ConversionOptions, build_output_filename, convert_image
from app.presets import get_preset


def make_image(size=(400, 300), mode="RGB", color=(30, 120, 200)) -> io.BytesIO:
    buffer = io.BytesIO()
    image = Image.new(mode, size, color)
    image.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer


def test_crop_conversion_outputs_exact_size_and_safe_filename():
    preset = get_preset("square_crop_1080")
    result = convert_image(
        source=make_image(),
        original_name="sample photo.png",
        preset=preset,
        options=ConversionOptions(format="jpg", quality=85, fit="crop"),
    )

    assert result.filename == "sample_photo_square_crop_1080.jpg"
    assert result.width == 1080
    assert result.height == 1080
    assert result.format == "jpeg"

    with Image.open(io.BytesIO(result.data)) as output:
        assert output.size == (1080, 1080)
        assert output.mode == "RGB"


def test_preserve_conversion_keeps_aspect_ratio_and_does_not_upscale():
    preset = get_preset("light_keep_ratio_2048")
    result = convert_image(
        source=make_image(size=(400, 300), color=(255, 0, 0)),
        original_name="wide.png",
        preset=preset,
        options=ConversionOptions(format="png"),
    )

    with Image.open(io.BytesIO(result.data)) as output:
        assert output.size == (400, 300)


def test_preserve_conversion_downsizes_large_image_to_max_edge():
    preset = get_preset("light_keep_ratio_1280")
    result = convert_image(
        source=make_image(size=(2000, 1500), color=(255, 0, 0)),
        original_name="large.png",
        preset=preset,
        options=ConversionOptions(format="jpeg"),
    )

    assert (result.width, result.height) == (1280, 960)


def test_stretch_conversion_changes_aspect_ratio_to_target_size():
    preset = get_preset("stretch_landscape_1600x900")
    result = convert_image(
        source=make_image(size=(400, 300)),
        original_name="sample.png",
        preset=preset,
        options=ConversionOptions(format="jpeg"),
    )

    with Image.open(io.BytesIO(result.data)) as output:
        assert output.size == (1600, 900)


def test_rgba_source_is_flattened_for_jpeg():
    preset = get_preset("square_crop_1080")
    source = make_image(mode="RGBA", color=(0, 255, 0, 120))

    result = convert_image(
        source=source,
        original_name="transparent.png",
        preset=preset,
        options=ConversionOptions(format="jpeg"),
    )

    with Image.open(io.BytesIO(result.data)) as output:
        assert output.mode == "RGB"
        assert output.size == (1080, 1080)


def test_rgba_source_keeps_alpha_for_png():
    preset = get_preset("square_crop_1080")
    source = make_image(mode="RGBA", color=(0, 255, 0, 120))

    result = convert_image(
        source=source,
        original_name="transparent.png",
        preset=preset,
        options=ConversionOptions(format="png", fit="crop"),
    )

    with Image.open(io.BytesIO(result.data)) as output:
        assert output.mode == "RGBA"
        assert output.size == (1080, 1080)
        assert output.getpixel((540, 540))[3] == 120


def test_build_output_filename_falls_back_to_ascii_safe_name():
    assert build_output_filename("宣伝 写真!!.png", "stretch_landscape_1600x900", "webp") == "image_stretch_landscape_1600x900.webp"


def test_multiple_results_can_be_zipped():
    preset = get_preset("square_crop_1200")
    result = convert_image(
        source=make_image(),
        original_name="sample.png",
        preset=preset,
        options=ConversionOptions(format="webp"),
    )

    archive_buffer = io.BytesIO()
    with zipfile.ZipFile(archive_buffer, "w") as archive:
        archive.writestr(result.filename, result.data)

    with zipfile.ZipFile(io.BytesIO(archive_buffer.getvalue())) as archive:
        assert archive.namelist() == ["sample_square_crop_1200.webp"]
