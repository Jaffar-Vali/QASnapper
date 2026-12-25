"""Word (.docx) document management, styling, and preview extraction."""

from qasnapper.document.preview_parser import extract_preview_snapshot
from qasnapper.document.service import EvidenceDocumentService
from qasnapper.document.styling import apply_heading_style, hex_to_rgb

__all__ = [
    "EvidenceDocumentService",
    "apply_heading_style",
    "extract_preview_snapshot",
    "hex_to_rgb",
]
