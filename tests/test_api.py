from __future__ import annotations

import io
import zipfile

from PIL import Image

from app.server import app


def png_bytes(size=(40, 30), color=(10, 20, 30)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format="PNG")
    return buffer.getvalue()


def test_convert_api_returns_zip_for_valid_image():
    with app.test_client() as client:
        response = client.post(
            "/api/convert",
            data={
                "images": (io.BytesIO(png_bytes()), "sample.png"),
                "presets": ["square_crop_1080"],
                "format": "jpeg",
                "quality": "88",
            },
            content_type="multipart/form-data",
        )

    assert response.status_code == 200
    assert response.content_type == "application/zip"
    with zipfile.ZipFile(io.BytesIO(response.data)) as archive:
        assert archive.namelist() == ["sample_square_crop_1080.jpg"]


def test_convert_api_rejects_invalid_quality():
    with app.test_client() as client:
        response = client.post(
            "/api/convert",
            data={
                "images": (io.BytesIO(png_bytes()), "sample.png"),
                "presets": ["square_crop_1080"],
                "format": "jpeg",
                "quality": "not-a-number",
            },
            content_type="multipart/form-data",
        )

    assert response.status_code == 400
    assert response.get_json()["error"] == "品質は数値で指定してください。"


def test_convert_api_includes_error_note_when_some_files_fail():
    with app.test_client() as client:
        response = client.post(
            "/api/convert",
            data={
                "images": [
                    (io.BytesIO(png_bytes()), "sample.png"),
                    (io.BytesIO(b"not an image"), "broken.png"),
                ],
                "presets": ["square_crop_1080"],
                "format": "jpeg",
                "quality": "88",
            },
            content_type="multipart/form-data",
        )

    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.data)) as archive:
        assert archive.namelist() == ["sample_square_crop_1080.jpg", "_conversion_errors.txt"]
        assert "broken.png" in archive.read("_conversion_errors.txt").decode("utf-8")
