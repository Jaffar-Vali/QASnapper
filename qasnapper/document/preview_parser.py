"""Extract lightweight preview items from a python-docx Document."""

import io
from typing import Any

from docx.document import Document as DocxDocument
from PIL import Image

from qasnapper.config import (
    DEFAULT_FONT_COLOR,
    DEFAULT_FONT_NAME,
    MAX_PREVIEW_FONT_SIZE,
    MIN_FONT_SIZE,
)
from qasnapper.models import (
    ImagePreviewItem,
    NoticePreviewItem,
    PreviewItem,
    PreviewSnapshot,
    SpacerPreviewItem,
    TextPreviewItem,
)

_EMBED_REL_ATTR = (
    "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"
)
_BLIP_XPATH = ".//*[local-name()='blip']"


def _extract_paragraph_style(paragraph: Any) -> tuple[str, int, str, bool]:
    """Read display font attributes from the first non-empty run in a paragraph."""
    is_heading = bool(paragraph.style and paragraph.style.name.startswith("Heading"))
    font_name = DEFAULT_FONT_NAME
    font_size = 12 if is_heading else 10
    color_hex = DEFAULT_FONT_COLOR if is_heading else "#222222"
    is_bold = is_heading

    for run in paragraph.runs:
        if not run.text.strip():
            continue
        if run.font.name:
            font_name = run.font.name
        if run.font.size is not None:
            font_size = max(
                MIN_FONT_SIZE,
                min(MAX_PREVIEW_FONT_SIZE, round(run.font.size.pt)),
            )
        if run.font.color and run.font.color.rgb is not None:
            color_hex = f"#{run.font.color.rgb}"
        if run.bold is not None:
            is_bold = bool(run.bold)
        break

    return font_name, font_size, color_hex, is_bold


def extract_preview_snapshot(doc: DocxDocument) -> PreviewSnapshot:
    """Parse paragraphs and embedded images into cached UI-agnostic preview items."""
    items: list[PreviewItem] = []
    image_count = 0

    for paragraph in doc.paragraphs:
        text = paragraph.text.strip()
        blips = paragraph._element.xpath(_BLIP_XPATH)

        if text:
            font_name, font_size, color_hex, is_bold = _extract_paragraph_style(
                paragraph
            )
            items.append(
                TextPreviewItem(
                    text=text,
                    font_name=font_name,
                    font_size=font_size,
                    color_hex=color_hex,
                    is_bold=is_bold,
                )
            )

        for blip in blips:
            rel_id = blip.get(_EMBED_REL_ATTR)
            if not rel_id:
                continue
            try:
                part = doc.part.related_parts[rel_id]
                pil_img = Image.open(io.BytesIO(part.blob))
                pil_img.load()
                items.append(ImagePreviewItem(image=pil_img))
                image_count += 1
            except Exception:
                items.append(NoticePreviewItem(message="[Could not preview image]"))

        if not text and not blips and items and items[-1].kind != "spacer":
            items.append(SpacerPreviewItem())

    return PreviewSnapshot(items=tuple(items), image_count=image_count)
