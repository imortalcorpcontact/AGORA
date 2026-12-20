import zipfile
from io import BytesIO

import pytest
from PIL import Image

from agora_api.file_validation import (
    FileValidationError,
    validate_image,
    validate_pdf,
    validate_text,
    validate_zip,
)


def make_image(format_name="PNG", size=(32, 32), color="red"):
    output = BytesIO()
    Image.new("RGB", size, color).save(output, format=format_name)
    return output.getvalue()


def make_animated_gif():
    output = BytesIO()
    frames = [
        Image.new("RGB", (16, 16), "red"),
        Image.new("RGB", (16, 16), "blue"),
    ]
    frames[0].save(
        output,
        format="GIF",
        save_all=True,
        append_images=frames[1:],
        duration=100,
        loop=0,
    )
    return output.getvalue()


def make_zip(files):
    output = BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_STORED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return output.getvalue()


def test_accepts_real_png_jpeg_webp():
    for image_format, mime in (
        ("PNG", "image/png"),
        ("JPEG", "image/jpeg"),
        ("WEBP", "image/webp"),
    ):
        assert validate_image(make_image(image_format), mime) == mime


def test_rejects_fake_or_malformed_images():
    for data in (
        b"\x89PNG\r\n\x1a\nnot a real image",
        b"\xff\xd8\xffnot a real jpeg",
        b"RIFFxxxxWEBPnot a real webp",
        b"<svg></svg>",
        b"",
    ):
        with pytest.raises(FileValidationError):
            validate_image(data)


def test_rejects_mime_mismatch():
    with pytest.raises(FileValidationError):
        validate_image(make_image("PNG"), "image/jpeg")


def test_rejects_oversized_dimensions(monkeypatch):
    from agora_api import file_validation

    monkeypatch.setattr(file_validation, "MAX_IMAGE_PIXELS", 100)

    with pytest.raises(FileValidationError):
        validate_image(make_image(size=(20, 20)))


def test_rejects_animation_when_not_allowed():
    with pytest.raises(FileValidationError):
        validate_image(make_animated_gif(), "image/gif")


def test_accepts_real_animated_gif():
    data = make_animated_gif()
    assert validate_image(data, "image/gif", allow_animation=True) == "image/gif"


def test_rejects_static_gif_when_animation_required():
    data = make_image("GIF")

    with pytest.raises(FileValidationError):
        validate_image(data, "image/gif", allow_animation=True)


def test_accepts_valid_zip():
    data = make_zip({"document.txt": b"Contenu de test"})
    validate_zip(data, "application/zip")


def test_rejects_invalid_zip():
    with pytest.raises(FileValidationError):
        validate_zip(b"not a zip archive", "application/zip")


def test_rejects_zip_path_traversal():
    data = make_zip({"../outside.txt": b"danger"})

    with pytest.raises(FileValidationError):
        validate_zip(data, "application/zip")


def test_accepts_minimal_valid_docx_container():
    data = make_zip({
        "[Content_Types].xml": b"<Types/>",
        "_rels/.rels": b"<Relationships/>",
        "word/document.xml": b"<document/>",
    })

    validate_zip(
        data,
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


def test_rejects_incomplete_office_document():
    data = make_zip({"document.txt": b"not an office document"})

    with pytest.raises(FileValidationError):
        validate_zip(
            data,
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )


def test_rejects_malformed_office_xml():
    data = make_zip({
        "[Content_Types].xml": b"<Types>",
        "_rels/.rels": b"<Relationships/>",
        "word/document.xml": b"<document/>",
    })

    with pytest.raises(FileValidationError):
        validate_zip(
            data,
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )


def test_validates_utf8_text():
    validate_text(b"Bonjour AGORA")

    for data in (b"", b"\x00", b"\xff\xfe\xff"):
        with pytest.raises(FileValidationError):
            validate_text(data)


def test_validates_pdf_structure():
    validate_pdf(b"%PDF-1.7\ncontenu\n%%EOF")

    with pytest.raises(FileValidationError):
        validate_pdf(b"%PDF-1.7\nfichier incomplet")


def test_store_private_file_permissions_and_content(tmp_path):
    import stat

    from agora_api.file_validation import store_private_file

    destination = store_private_file(
        tmp_path / "private",
        "test.bin",
        b"contenu prive",
    )

    assert destination.read_bytes() == b"contenu prive"
    assert stat.S_IMODE(destination.stat().st_mode) == 0o600
    assert stat.S_IMODE(destination.parent.stat().st_mode) == 0o700


def test_store_private_file_does_not_overwrite(tmp_path):
    from agora_api.file_validation import store_private_file

    store_private_file(tmp_path, "test.bin", b"premier")

    with pytest.raises(FileExistsError):
        store_private_file(tmp_path, "test.bin", b"second")

    assert (tmp_path / "test.bin").read_bytes() == b"premier"


def test_store_private_file_rejects_unsafe_names(tmp_path):
    from agora_api.file_validation import store_private_file

    for name in (
        "",
        ".",
        "..",
        "../danger",
        "folder/file",
        "folder\\\\file",
        "C:danger",
        "nom-é",
    ):
        with pytest.raises(FileValidationError):
            store_private_file(tmp_path, name, b"contenu")
