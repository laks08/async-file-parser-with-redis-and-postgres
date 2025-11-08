from pathlib import Path

from PIL import Image, ExifTags


EXIF_LABELS = {v: k for k, v in ExifTags.TAGS.items()}


def parse_image(path: Path) -> dict:
    with Image.open(path) as img:
        width, height = img.size
        payload = {
            "type": "image",
            "format": img.format,
            "mode": img.mode,
            "width": width,
            "height": height,
        }

        exif_data = {}
        if getattr(img, "_getexif", None):
            exif = img._getexif() or {}
            for key, value in exif.items():
                label = EXIF_LABELS.get(key, str(key))
                exif_data[label] = value
        if exif_data:
            payload["exif"] = exif_data
        return payload
