from __future__ import annotations

import io
import zipfile
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from flask import Flask, jsonify, render_template, request, send_file

from app.image_processor import ConversionOptions, convert_image
from app.presets import PRESETS, get_preset, grouped_presets


MAX_UPLOAD_MB = 256


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024

    @app.get("/")
    def index():
        return render_template("index.html", preset_groups=grouped_presets())

    @app.get("/api/presets")
    def presets():
        return jsonify([preset.as_dict() for preset in PRESETS])

    @app.post("/convert")
    @app.post("/api/convert")
    def convert():
        uploaded_files = request.files.getlist("images")
        preset_ids = request.form.getlist("presets")
        output_format = request.form.get("format", "jpeg")
        try:
            quality = int(request.form.get("quality", "88"))
        except ValueError:
            return jsonify({"error": "品質は数値で指定してください。"}), 400

        if not uploaded_files or all(not item.filename for item in uploaded_files):
            return jsonify({"error": "画像ファイルを選択してください。"}), 400

        if not preset_ids:
            return jsonify({"error": "変換プリセットを1つ以上選択してください。"}), 400

        try:
            selected_presets = [get_preset(preset_id) for preset_id in preset_ids]
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        options = ConversionOptions(format=output_format, quality=quality)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        archive_name = f"sns_exports_{timestamp}_{uuid4().hex[:8]}.zip"
        archive_buffer = io.BytesIO()

        converted_count = 0
        used_names: dict[str, int] = {}
        failures: list[str] = []
        with zipfile.ZipFile(archive_buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for uploaded_file in uploaded_files:
                if not uploaded_file.filename:
                    continue

                source_bytes = uploaded_file.read()
                for preset in selected_presets:
                    try:
                        result = convert_image(
                            source=io.BytesIO(source_bytes),
                            original_name=uploaded_file.filename,
                            preset=preset,
                            options=options,
                        )
                    except ValueError as exc:
                        failures.append(f"{uploaded_file.filename}: {exc}")
                        continue

                    archive.writestr(_unique_archive_name(result.filename, used_names), result.data)
                    converted_count += 1

            if failures and converted_count > 0:
                archive.writestr("_conversion_errors.txt", "\n".join(failures))

        if converted_count == 0:
            detail = failures[0] if failures else "変換できる画像がありませんでした。"
            return jsonify({"error": detail}), 400

        archive_buffer.seek(0)

        return send_file(
            archive_buffer,
            as_attachment=True,
            download_name=archive_name,
            mimetype="application/zip",
        )

    @app.errorhandler(413)
    def file_too_large(_error):
        return jsonify({"error": f"アップロードは合計{MAX_UPLOAD_MB}MBまでです。"}), 413

    return app


def _unique_archive_name(filename: str, used_names: dict[str, int]) -> str:
    count = used_names.get(filename, 0)
    used_names[filename] = count + 1

    if count == 0:
        return filename

    path = Path(filename)
    return f"{path.stem}_{count + 1}{path.suffix}"


app = create_app()
