"""Shared data models passed between capture, document, and UI layers."""

from dataclasses import dataclass
from typing import Literal, Union

from PIL import Image

from qasnapper.config import (
    DEFAULT_FONT_COLOR,
    DEFAULT_FONT_NAME,
    DEFAULT_FONT_SIZE,
)


@dataclass(frozen=True)
class HeadingStyle:
    """Typography settings applied to a single captured heading."""

    font_name: str = DEFAULT_FONT_NAME
    font_size: int = DEFAULT_FONT_SIZE
    color_hex: str = DEFAULT_FONT_COLOR


@dataclass(frozen=True)
class TextPreviewItem:
    """A text paragraph rendered inside the Quick Look preview."""

    text: str
    font_name: str
    font_size: int
    color_hex: str
    is_bold: bool
    kind: Literal["text"] = "text"


@dataclass(frozen=True)
class ImagePreviewItem:
    """An embedded image cached in memory for fast preview resizing."""

    image: Image.Image
    kind: Literal["image"] = "image"


@dataclass(frozen=True)
class NoticePreviewItem:
    """A fallback message shown when an embedded asset cannot be decoded."""

    message: str
    kind: Literal["notice"] = "notice"


@dataclass(frozen=True)
class SpacerPreviewItem:
    """A compact vertical gap representing an empty spacer paragraph."""

    kind: Literal["spacer"] = "spacer"


PreviewItem = Union[
    TextPreviewItem,
    ImagePreviewItem,
    NoticePreviewItem,
    SpacerPreviewItem,
]


@dataclass(frozen=True)
class PreviewSnapshot:
    """Extracted document content ready for rendering in the Quick Look panel."""

    items: tuple[PreviewItem, ...]
    image_count: int
