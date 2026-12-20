from __future__ import annotations

import os
import warnings
import zipfile
from io import BytesIO
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree

from PIL import Image, UnidentifiedImageError

MAX_IMAGE_PIXELS = 20_000_000
MAX_IMAGE_DIMENSION = 8192
MAX_GIF_FRAMES = 100

MAX_ARCHIVE_ENTRIES = 1000
MAX_ARCHIVE_UNCOMPRESSED = 250 * 1024 * 1024
MAX_ARCHIVE_RATIO = 1000

IMAGE_FORMATS = {
    "PNG": "image/png",
    "JPEG": "image/jpeg",
    "WEBP": "image/webp",
    "GIF": "image/gif",
}

OFFICE_CONTENT_TYPES = {
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        ("word/document.xml",),
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet":
        ("xl/workbook.xml",),
    "application/vnd.openxmlformats-officedocument.presentationml.presentation":
        ("ppt/presentation.xml",),
}


class FileValidationError(ValueError):
    """Fichier invalide ou non conforme au format annoncé."""


def validate_image(
    data: bytes,
    expected_mime: str | None = None,
    *,
    allow_animation: bool = False,
) -> str:
    if not data:
        raise FileValidationError("Image vide.")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)

            with Image.open(BytesIO(data)) as image:
                image_format = image.format
                detected_mime = IMAGE_FORMATS.get(image_format)

                if detected_mime is None:
                    raise FileValidationError("Format d'image non autorisé.")

                if expected_mime is not None and detected_mime != expected_mime:
                    raise FileValidationError("Le format réel ne correspond pas au type annoncé.")

                if image.width <= 0 or image.height <= 0:
                    raise FileValidationError("Dimensions invalides.")

                if (
                    image.width > MAX_IMAGE_DIMENSION
                    or image.height > MAX_IMAGE_DIMENSION
                    or image.width * image.height > MAX_IMAGE_PIXELS
                ):
                    raise FileValidationError("Dimensions d'image trop importantes.")

                frame_count = getattr(image, "n_frames", 1)

                if frame_count > 1 and not allow_animation:
                    raise FileValidationError("Les images animées ne sont pas autorisées.")

                if image_format == "GIF":
                    if not allow_animation or frame_count < 2:
                        raise FileValidationError("Un GIF animé est requis.")

                    if frame_count > MAX_GIF_FRAMES:
                        raise FileValidationError("GIF contenant trop d'images.")

                    if image.width * image.height * frame_count > MAX_IMAGE_PIXELS:
                        raise FileValidationError("GIF trop volumineux à décoder.")

                image.verify()

            with Image.open(BytesIO(data)) as image:
                for index in range(getattr(image, "n_frames", 1)):
                    image.seek(index)
                    image.load()

        return detected_mime

    except FileValidationError:
        raise
    except (
        OSError,
        ValueError,
        SyntaxError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        UnidentifiedImageError,
    ) as exc:
        raise FileValidationError("Image invalide ou dangereuse.") from exc


def validate_zip(
    data: bytes,
    expected_mime: str,
) -> None:
    if expected_mime not in {
        "application/zip",
        *OFFICE_CONTENT_TYPES,
    }:
        raise FileValidationError("Type d'archive non autorisé.")

    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            entries = archive.infolist()

            if not entries or len(entries) > MAX_ARCHIVE_ENTRIES:
                raise FileValidationError("Nombre de fichiers ZIP invalide.")

            names: set[str] = set()
            total_size = 0

            for entry in entries:
                path = PurePosixPath(entry.filename)

                if (
                    path.is_absolute()
                    or ".." in path.parts
                    or "\\" in entry.filename
                    or entry.filename in names
                    or entry.flag_bits & 0x1
                ):
                    raise FileValidationError("Entrée ZIP non autorisée.")

                names.add(entry.filename)
                total_size += entry.file_size

                if total_size > MAX_ARCHIVE_UNCOMPRESSED:
                    raise FileValidationError("Archive décompressée trop volumineuse.")

                if entry.file_size and entry.compress_size == 0:
                    raise FileValidationError("Archive ZIP suspecte.")

                if entry.compress_size and entry.file_size / entry.compress_size > MAX_ARCHIVE_RATIO:
                    raise FileValidationError("Taux de compression excessif.")

            if expected_mime in OFFICE_CONTENT_TYPES:
                required = {
                    "[Content_Types].xml",
                    "_rels/.rels",
                    *OFFICE_CONTENT_TYPES[expected_mime],
                }

                if not required.issubset(names):
                    raise FileValidationError("Document Office incomplet.")

                for name in names:
                    if name.endswith((".xml", ".rels")):
                        ElementTree.fromstring(archive.read(name))

            damaged_entry = archive.testzip()

            if damaged_entry is not None:
                raise FileValidationError("Archive ZIP endommagée.")

    except FileValidationError:
        raise
    except (
        OSError,
        ValueError,
        KeyError,
        RuntimeError,
        zipfile.BadZipFile,
        ElementTree.ParseError,
    ) as exc:
        raise FileValidationError("Archive ZIP invalide.") from exc


def validate_text(data: bytes) -> None:
    if not data or b"\x00" in data:
        raise FileValidationError("Fichier texte vide ou invalide.")

    try:
        data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise FileValidationError("Le fichier texte doit être encodé en UTF-8.") from exc


def validate_pdf(data: bytes) -> None:
    if (
        not data.startswith(b"%PDF-")
        or b"%%EOF" not in data[-2048:]
    ):
        raise FileValidationError("Document PDF invalide.")



def store_private_file(directory: Path, storage_key: str, data: bytes) -> Path:
    """Écrit un fichier privé sans écraser un fichier existant."""
    if (
        not storage_key
        or len(storage_key) > 255
        or not storage_key.isascii()
        or not storage_key[0].isalnum()
        or any(not (char.isalnum() or char in "._-") for char in storage_key)
    ):
        raise FileValidationError("Nom de fichier de stockage invalide.")

    root = directory.resolve()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(root, 0o700)

    destination = root / storage_key
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    flags |= getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_CLOEXEC", 0)

    descriptor = os.open(destination, flags, 0o600)

    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "wb") as stored_file:
            descriptor = -1
            stored_file.write(data)
    except BaseException:
        if descriptor >= 0:
            os.close(descriptor)
        destination.unlink(missing_ok=True)
        raise

    return destination
