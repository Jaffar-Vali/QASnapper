"""Business logic for creating, opening, saving, and editing QA evidence .docx files."""

import io
import os
import tempfile
from typing import Any, Optional

from docx import Document
from docx.document import Document as DocxDocument
from docx.shared import Inches
from docx.text.run import Run
from PIL import Image

from qasnapper.config import IMAGE_DPI, MAX_IMAGE_WIDTH_INCHES
from qasnapper.document.preview_parser import extract_preview_snapshot
from qasnapper.document.styling import apply_heading_style
from qasnapper.models import HeadingStyle, PreviewSnapshot

_IMAGE_DRAWING_XPATH = "./w:drawing[.//*[local-name()='blip']]"


def encode_image_for_word(image: Image.Image) -> tuple[io.BytesIO, float]:
    """Encode a PIL image as PNG bytes and compute a Word-friendly width in inches."""
    stream = io.BytesIO()
    image.save(stream, format="PNG")
    stream.seek(0)
    width_inches = min(image.width / IMAGE_DPI, MAX_IMAGE_WIDTH_INCHES)
    return stream, width_inches


class EvidenceDocumentService:
    """Stateful manager around an active python-docx Document (UI-independent)."""

    def __init__(self, doc: Optional[DocxDocument] = None) -> None:
        self.doc: DocxDocument = doc if doc is not None else Document()
        self.current_file: Optional[str] = None
        self.has_unsaved: bool = False
        self._last_mtime_ns: Optional[int] = None

    @staticmethod
    def _read_mtime_ns(file_path: str) -> Optional[int]:
        try:
            return os.stat(file_path).st_mtime_ns
        except OSError:
            return None

    def is_active_file_missing(self) -> bool:
        """Return True if an active file path was set but no longer exists on disk."""
        return bool(self.current_file and not os.path.exists(self.current_file))

    def has_external_modification(self) -> bool:
        """Return True if the active file on disk changed since we opened/saved it."""
        if not self.current_file or self._last_mtime_ns is None:
            return False
        current_mtime = self._read_mtime_ns(self.current_file)
        return current_mtime is not None and current_mtime != self._last_mtime_ns

    def save(self, file_path: Optional[str] = None) -> str:
        """Atomically save the active document to `file_path` (or `current_file`)."""
        target = file_path or self.current_file
        if not target:
            raise ValueError("No target file path specified for saving.")

        target_dir = os.path.dirname(os.path.abspath(target)) or "."
        tmp_path: Optional[str] = None
        try:
            fd, tmp_path = tempfile.mkstemp(
                prefix=".qasnapper_",
                suffix=".docx",
                dir=target_dir,
            )
            os.close(fd)
            self.doc.save(tmp_path)
            os.replace(tmp_path, target)
            tmp_path = None
        except OSError:
            self.has_unsaved = True
            raise
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

        self.current_file = target
        self.has_unsaved = False
        self._last_mtime_ns = self._read_mtime_ns(target)
        return target

    def new_document(self) -> None:
        """Start a fresh blank document without modifying any file on disk."""
        self.doc = Document()
        self.current_file = None
        self.has_unsaved = False
        self._last_mtime_ns = None

    def open(self, file_path: str) -> None:
        """Load an existing `.docx` file and make it the active target document."""
        loaded_doc = Document(file_path)
        self.doc = loaded_doc
        self.current_file = file_path
        self.has_unsaved = False
        self._last_mtime_ns = self._read_mtime_ns(file_path)

    def find_last_image_location(self) -> tuple[Optional[Run], Optional[Any]]:
        """Return the `(run, w:drawing element)` for the last embedded picture."""
        for paragraph in reversed(self.doc.paragraphs):
            for run in reversed(paragraph.runs):
                drawings = run._element.xpath(_IMAGE_DRAWING_XPATH)
                if drawings:
                    return run, drawings[-1]
        return None, None

    def has_images(self) -> bool:
        """Return True when the document contains at least one replaceable image."""
        run, _ = self.find_last_image_location()
        return run is not None

    def append_capture(
        self,
        image: Image.Image,
        heading_text: str,
        style: Optional[HeadingStyle] = None,
    ) -> None:
        """Append an optional styled Heading 2 followed by the captured image."""
        stream, width_inches = encode_image_for_word(image)

        cleaned_heading = heading_text.strip()
        if cleaned_heading:
            heading = self.doc.add_heading("", level=2)
            run = heading.add_run(cleaned_heading)
            apply_heading_style(run, style or HeadingStyle())

        self.doc.add_picture(stream, width=Inches(width_inches))
        self.doc.add_paragraph("")
        self.has_unsaved = True

    def append_text(
        self,
        text: str,
        style: Optional[HeadingStyle] = None,
    ) -> bool:
        """Append a standalone main heading (Heading 1) without a screenshot."""
        cleaned = text.strip()
        if not cleaned:
            return False

        heading = self.doc.add_heading("", level=1)
        run = heading.add_run(cleaned)
        apply_heading_style(run, style or HeadingStyle())
        self.has_unsaved = True
        return True

    def replace_last_image(self, image: Image.Image) -> bool:
        """Replace the last embedded image in place, preserving surrounding text."""
        run, old_drawing = self.find_last_image_location()
        if run is None or old_drawing is None:
            return False

        stream, width_inches = encode_image_for_word(image)
        old_idx = list(run._element).index(old_drawing)
        run._element.remove(old_drawing)
        run.add_picture(stream, width=Inches(width_inches))
        new_drawing = run._element[-1]
        run._element.insert(old_idx, new_drawing)

        self.has_unsaved = True
        return True

    def build_preview_snapshot(self) -> PreviewSnapshot:
        """Return extracted preview items and image count for the active document."""
        return extract_preview_snapshot(self.doc)
