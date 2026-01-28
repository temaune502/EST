import os
import platform
import mimetypes
from datetime import datetime
from typing import Optional, Dict, Any, Tuple
from PIL import Image
from PIL.ExifTags import TAGS

def get_file_metadata(path: str) -> Dict[str, Any]:
    """
    Повертає загальні метадані файлу: розмір, дата створення, MIME-тип.
    """
    stat = os.stat(path)
    mime_type, _ = mimetypes.guess_type(path)

    if platform.system() == "Windows":
        creation_time = stat.st_ctime
    else:
        try:
            creation_time = stat.st_birthtime
        except AttributeError:
            creation_time = stat.st_mtime

    return {
        "size_bytes": stat.st_size,
        "creation_time": datetime.fromtimestamp(creation_time).isoformat(),
        "modification_time": datetime.fromtimestamp(stat.st_mtime).isoformat(),
        "mime_type": mime_type or "unknown"
    }

def get_image_info(path: str) -> Dict[str, Any]:
    """
    Повертає основну інформацію про зображення.
    """
    with Image.open(path) as img:
        return {
            "format": img.format,
            "mode": img.mode,
            "size": img.size,  # (width, height)
            "palette": img.palette is not None,
            "path": path
        }

def get_exif_data(path: str) -> Dict[str, Any]:
    """
    Повертає EXIF-дані зображення (якщо є).
    """
    exif_data = {}
    try:
        with Image.open(path) as img:
            exif = img._getexif()
            if exif:
                for tag_id, value in exif.items():
                    tag = TAGS.get(tag_id, tag_id)
                    exif_data[tag] = value
    except Exception as e:
        exif_data["error"] = str(e)
    return exif_data

def convert_image(path: str, output_format: str, output_path: Optional[str] = None) -> str:
    """
    Конвертує зображення у заданий формат.
    """
    with Image.open(path) as img:
        if img.mode in ("RGBA", "P") and output_format.upper() == "JPEG":
            img = img.convert("RGB")

        if output_path is None:
            base = os.path.splitext(path)[0]
            output_path = f"{base}.{output_format.lower()}"

        img.save(output_path, format=output_format)
    return output_path

def resize_image(path: str, width: int, height: int, output_path: Optional[str] = None) -> str:
    """
    Змінює розмір зображення.
    """
    with Image.open(path) as img:
        resized = img.resize((width, height), Image.Resampling.LANCZOS)
        if output_path is None:
            base = os.path.splitext(path)[0]
            ext = os.path.splitext(path)[1]
            output_path = f"{base}_resized{ext}"
        resized.save(output_path)
    return output_path
