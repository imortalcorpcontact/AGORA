from agora_api.reporting import _image_type


def test_accepts_png_signature() -> None:
    assert _image_type(b"\x89PNG\r\n\x1a\nrest") == "image/png"


def test_accepts_jpeg_signature() -> None:
    assert _image_type(b"\xff\xd8\xffrest") == "image/jpeg"


def test_accepts_webp_signature() -> None:
    assert _image_type(b"RIFFxxxxWEBPrest") == "image/webp"


def test_rejects_svg_and_unknown_files() -> None:
    assert _image_type(b"<svg></svg>") is None
    assert _image_type(b"not an image") is None
