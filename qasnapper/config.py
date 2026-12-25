"""Central configuration and UI defaults for QASnapper."""

APP_TITLE = "QA Evidence Snapper"
DEFAULT_DOC_FILENAME = "Test_Evidence.docx"
DOCX_FILETYPES = [("Word Documents", "*.docx")]

# Capture & image sizing
CAPTURE_DELAY_MS = 200
IMAGE_DPI = 96
MAX_IMAGE_WIDTH_INCHES = 6.0
MIN_CROP_SIZE_PX = 5

# Heading styling defaults
DEFAULT_FONT_NAME = "Calibri"
DEFAULT_FONT_SIZE = 13
DEFAULT_FONT_COLOR = "#2F5496"
MIN_FONT_SIZE = 8
MAX_FONT_SIZE = 72
MAX_PREVIEW_FONT_SIZE = 22

FONT_FAMILIES = (
    "Calibri",
    "Arial",
    "Segoe UI",
    "Times New Roman",
    "Verdana",
    "Tahoma",
    "Georgia",
    "Consolas",
    "Courier New",
)

PRESET_COLORS = (
    "#000000",  # Black
    "#2F5496",  # Blue
    "#C62828",  # Red
    "#2E7D32",  # Green
    "#EF6C00",  # Orange
)

# File label display
MAX_FILENAME_DISPLAY_LEN = 58

# Window opacity bounds (Full mode slider)
MIN_OPACITY_PERCENT = 35
MAX_OPACITY_PERCENT = 100
DEFAULT_OPACITY_PERCENT = 100

# Quick Look preview sizing
PREVIEW_DEFAULT_MIN_WIDTH = 460
PREVIEW_MIN_HEIGHT = 160
PREVIEW_INITIAL_MAX_HEIGHT = 340
PREVIEW_INITIAL_MIN_HEIGHT = 220
PREVIEW_INITIAL_HEIGHT_RATIO = 0.32
PREVIEW_MAX_WIDTH_RATIO = 0.85
PREVIEW_MAX_HEIGHT_RATIO = 0.68
PREVIEW_RESIZE_STEP_PX = 90
PREVIEW_SCROLL_UNITS = 3

# Theme colors
COLORS = {
    "btn_new": "#5C6BC0",
    "btn_open": "#607D8B",
    "btn_help": "#455A64",
    "btn_preview": "#00897B",
    "btn_full": "#4CAF50",
    "btn_crop": "#FF9800",
    "btn_replace": "#7B1FA2",
    "btn_save": "#2196F3",
    "btn_add": "#00838F",
    "btn_pin": "#546E7A",
    "btn_reset": "#D84315",
    "text_muted": "#555555",
    "text_saved": "#1B5E20",
    "text_unsaved": "#C62828",
    "preview_bg": "#ECEFF1",
    "preview_border": "#90A4AE",
    "preview_canvas_border": "#B0BEC5",
    "preview_header_text": "#37474F",
    "preview_subtext": "#455A64",
    "preview_empty_text": "#78909C",
    "page_bg": "#FFFFFF",
    "crop_outline": "#FF3B30",
    "tour_bg": "#FFFFFF",
    "tour_border": "#1565C0",
    "tour_title": "#0D47A1",
    "tour_text": "#263238",
    "tour_step_text": "#546E7A",
    "tour_highlight_btn": "#FFD54F",
    "tour_highlight_btn_fg": "#111111",
    "tour_highlight_field": "#FFF9C4",
    "tour_btn_next": "#1976D2",
}
