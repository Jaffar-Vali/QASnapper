"""Typography and OOXML styling helpers for python-docx runs."""

from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor
from docx.text.run import Run

from qasnapper.models import HeadingStyle

_THEME_FONT_ATTRS = (
    "w:asciiTheme",
    "w:hAnsiTheme",
    "w:eastAsiaTheme",
    "w:cstheme",
)


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """Convert a `#RRGGBB` or `RRGGBB` hex string to an `(R, G, B)` tuple."""
    value = hex_color.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def apply_heading_style(run: Run, style: HeadingStyle) -> None:
    """Apply font family, size, and color while clearing Word theme overrides."""
    run.font.name = style.font_name
    run.font.size = Pt(style.font_size)
    red, green, blue = hex_to_rgb(style.color_hex)
    run.font.color.rgb = RGBColor(red, green, blue)

    # Clear Heading 2 theme font attributes so Word renders the exact chosen font
    r_fonts = run._element.get_or_add_rPr().get_or_add_rFonts()
    for theme_attr in _THEME_FONT_ATTRS:
        r_fonts.attrib.pop(qn(theme_attr), None)
    r_fonts.set(qn("w:ascii"), style.font_name)
    r_fonts.set(qn("w:hAnsi"), style.font_name)
    r_fonts.set(qn("w:cs"), style.font_name)
