"""Unit tests for document service, styling, and preview snapshot extraction."""

import io
import os
import tempfile
import unittest

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor
from PIL import Image

from qasnapper.document import EvidenceDocumentService, hex_to_rgb
from qasnapper.models import HeadingStyle, ImagePreviewItem, TextPreviewItem


def _shape_details(doc: Document, index: int):
    shape = doc.inline_shapes[index]
    blip = shape._inline.xpath(".//*[local-name()='blip']")[0]
    rid = blip.get(
        "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"
    )
    img_bytes = doc.part.related_parts[rid].blob
    image = Image.open(io.BytesIO(img_bytes))
    return (
        image.size,
        image.getpixel((5, 5)),
        shape.width / 914400,
        shape.height / 914400,
    )


class DocumentServiceTest(unittest.TestCase):
    def test_hex_to_rgb(self):
        self.assertEqual(hex_to_rgb("#2F5496"), (0x2F, 0x54, 0x96))
        self.assertEqual(hex_to_rgb("C62828"), (0xC6, 0x28, 0x28))

    def test_save_empty_and_append_without_auto_numbering(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "empty.docx")
            service = EvidenceDocumentService()
            service.save(path)
            self.assertTrue(os.path.exists(path))
            self.assertEqual(service.current_file, path)
            self.assertFalse(service.has_unsaved)

            img = Image.new("RGB", (120, 60), (20, 80, 160))
            style = HeadingStyle(font_name="Arial", font_size=16, color_hex="#C62828")
            service.append_capture(img, "Login Page", style)
            service.append_capture(img, "   ", style)  # Blank heading adds no heading
            self.assertTrue(service.has_unsaved)
            service.save()
            self.assertFalse(service.has_unsaved)

            reloaded = Document(path)
            headings = [p for p in reloaded.paragraphs if p.style.name == "Heading 2"]
            self.assertEqual(len(headings), 1)
            run = headings[0].runs[0]
            self.assertEqual(run.text, "Login Page")
            self.assertEqual(run.font.name, "Arial")
            self.assertEqual(run.font.size, Pt(16))
            self.assertEqual(run.font.color.rgb, RGBColor(0xC6, 0x28, 0x28))
            r_fonts = run._element.rPr.rFonts
            self.assertEqual(r_fonts.get(qn("w:ascii")), "Arial")
            self.assertEqual(r_fonts.get(qn("w:hAnsi")), "Arial")
            self.assertEqual(r_fonts.get(qn("w:cs")), "Arial")
            self.assertIsNone(r_fonts.get(qn("w:asciiTheme")))
            self.assertEqual(len(reloaded.inline_shapes), 2)

    def test_replace_last_image_preserves_order_and_updates_aspect_ratio(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "replace.docx")
            service = EvidenceDocumentService()
            self.assertFalse(service.has_images())
            self.assertFalse(service.replace_last_image(Image.new("RGB", (10, 10))))

            img1 = Image.new("RGB", (100, 50), (255, 0, 0))
            img2 = Image.new("RGB", (200, 100), (0, 0, 255))
            img3 = Image.new("RGB", (400, 100), (0, 200, 0))
            service.append_capture(img1, "First")
            service.append_capture(img2, "Second")
            service.doc.add_paragraph("Trailing note")

            self.assertTrue(service.replace_last_image(img3))
            service.save(path)

            reloaded = Document(path)
            self.assertEqual(len(reloaded.inline_shapes), 2)
            self.assertEqual(_shape_details(reloaded, 0)[:2], ((100, 50), (255, 0, 0)))
            size, color, width_in, height_in = _shape_details(reloaded, 1)
            self.assertEqual((size, color), ((400, 100), (0, 200, 0)))
            self.assertAlmostEqual(width_in, 400 / 96, places=2)
            self.assertAlmostEqual(height_in, 100 / 96, places=2)
            self.assertEqual(reloaded.paragraphs[-1].text, "Trailing note")

    def test_build_preview_snapshot_extracts_styled_text_and_images(self):
        service = EvidenceDocumentService()
        img = Image.new("RGB", (300, 150), (40, 140, 90))
        service.append_capture(
            img,
            "Dashboard",
            HeadingStyle(font_name="Georgia", font_size=14, color_hex="#2E7D32"),
        )
        snapshot = service.build_preview_snapshot()
        self.assertEqual(snapshot.image_count, 1)
        texts = [item for item in snapshot.items if isinstance(item, TextPreviewItem)]
        images = [item for item in snapshot.items if isinstance(item, ImagePreviewItem)]
        self.assertEqual(len(texts), 1)
        self.assertEqual(texts[0].text, "Dashboard")
        self.assertEqual(texts[0].font_name, "Georgia")
        self.assertEqual(texts[0].font_size, 14)
        self.assertEqual(texts[0].color_hex, "#2E7D32")
        self.assertEqual(len(images), 1)
        self.assertEqual(images[0].image.size, (300, 150))

    def test_append_text_adds_styled_paragraph_without_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "notes.docx")
            service = EvidenceDocumentService()
            self.assertFalse(service.append_text("   "))
            self.assertFalse(service.has_unsaved)

            style = HeadingStyle(font_name="Arial", font_size=11, color_hex="#1B5E20")
            self.assertTrue(service.append_text("Verified API returned 200 OK", style))
            self.assertTrue(service.has_unsaved)
            service.save(path)

            reloaded = Document(path)
            self.assertEqual(len(reloaded.inline_shapes), 0)
            self.assertEqual(len(reloaded.paragraphs), 1)
            p = reloaded.paragraphs[0]
            self.assertEqual(p.style.name, "Heading 1")
            run = p.runs[0]
            self.assertEqual(run.text, "Verified API returned 200 OK")
            self.assertEqual(run.font.name, "Arial")
            self.assertEqual(run.font.size, Pt(11))
            self.assertEqual(run.font.color.rgb, RGBColor(0x1B, 0x5E, 0x20))

    def test_detects_external_file_modification_and_keeps_original_on_failed_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "shared.docx")
            service = EvidenceDocumentService()
            service.append_capture(Image.new("RGB", (50, 50), "red"), "Original")
            service.save(path)
            self.assertFalse(service.has_external_modification())

            # Simulate another program editing the file on disk
            external = Document(path)
            external.add_paragraph("Edited in Word")
            external.save(path)
            os.utime(path, ns=(service._last_mtime_ns + 5_000_000_000, service._last_mtime_ns + 5_000_000_000))
            self.assertTrue(service.has_external_modification())
            self.assertFalse(service.is_active_file_missing())

            os.remove(path)
            self.assertTrue(service.is_active_file_missing())
            self.assertFalse(service.has_external_modification())


if __name__ == "__main__":
    unittest.main()
