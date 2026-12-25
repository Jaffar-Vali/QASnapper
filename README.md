Download For Windows: https://github.com/Jaffar-Vali/QASnapper/releases/latest/download/QASnapper.exe

<img width="603" height="133" alt="image" src="https://github.com/user-attachments/assets/d524f129-ae63-451e-8e7d-0f70d1033604" />





# QASnapper

A lightweight, **always-on-top** desktop tool built for **fast, uninterrupted QA screenshot capture**—for example, when testing web pages or desktop apps.

Instead of switching back and forth between your browser, Snipping Tool, and Microsoft Word to paste and label every screenshot, QASnapper floats cleanly over your screen: **click a button, capture, and move straight to the next page** while your `.docx` evidence document is built automatically in the background.

## Features

- **Zero Window-Switching Workflow:** Stays on top of your browser or app, hides itself during capture, and appends straight to your `.docx` file so you can keep testing without breaking flow.
- **Use Case & Step Headings:** Add main **Use Case** headings (`Heading 1`, without a screenshot) via **Add**, and per-screenshot **Step Headings** (`Heading 2`, no auto-numbering).
- **Full Screen & Crop Snap:** Capture the full screen or drag to crop any region (with DPI-aware scaling so nothing looks zoomed or clipped on HiDPI displays).
- **New, Open & Save `.docx`:** Start a fresh document anytime with **New**, save even an empty `.docx` first, or **Open** an existing `.docx` to continue appending directly into it (with full filename tooltip on hover).
- **Auto-Save & Data-Loss Protection:** Once a `.docx` file is saved or opened, every capture, heading, and replacement saves atomically—plus unsaved-changes prompts on close and warnings if the file was edited externally in Word.
- **Replace Last:** Re-crop a region (or the full screen) to replace only the last image in place—preserving headings, surrounding text, and aspect ratio.
- **Heading Font, Size & Color:** Pick font family, size (`8–72 pt`), quick color presets, or any custom color from the native color picker. Styles apply cleanly to each **Use Case** and **Step Heading**.
- **Quick Look Preview:** Toggle a read-only, scrollable mini preview panel docked right beneath the toolbar, with `−` / `+` resize controls and live updates after each capture or replacement.
- **Clear Heading Toggle:** Checkbox beside **Quick Look** (checked by default) to automatically clear **Use Case** and **Step Heading** after adding/snapping, or uncheck it to reuse and edit part of the same text.
- **Built-in Guided Tour (`?`):** Click the **`?`** button beside **Open** for an interactive step-by-step spotlight walkthrough of every control.
- **Cross-Platform Handling:** Windows DPI awareness, macOS Screen Recording permission check/prompt on launch, and automatic Linux CLI fallbacks (`gnome-screenshot`, `spectacle`, `grim`, `scrot`) when `ImageGrab` is unavailable.

## Installation

### Requirements
- Python **3.10+** (with Tkinter included)
- `Pillow>=10.0.0`
- `python-docx>=1.0.0`

### Setup
```bash
git clone https://github.com/Jaffar-Vali/QASnapper.git
cd QASnapper
pip install -r requirements.txt
```

## Usage

Run either command:

```bash
python -m qasnapper
# or
python qa_snapper_crop.py
```

1. *(Optional)* Click **Save .docx** to create an empty evidence document, **Open** to append to an existing `.docx`, or **New** to start a fresh document anytime.
2. *(Optional)* Enter a **Use Case** title and click **Add** (or press `Enter`) to insert a main heading without a screenshot.
3. Enter a **Step Heading** (optional) and pick your **Font**, **Size**, and **Color**.
4. Click **Full Screen** (or press `Enter`) or **Crop Snap** to capture, then move straight to the next page—uncheck **Clear heading** if you want to reuse and edit the same text.
5. Made a mistake? Click **Replace Last** to re-crop and overwrite the last image in place.
6. Click **Quick Look** to inspect the document directly below the toolbar and use **− / +** to resize the preview.

## Platform Notes

- **Windows (32-bit & 64-bit):** Works out of the box with native per-monitor DPI awareness.
- **macOS:** On first launch, QASnapper checks and requests **Screen Recording** permission (`System Settings → Privacy & Security → Screen Recording`). After enabling it, quit and reopen the app.
- **Linux:** Works directly on X11 via Pillow. On Wayland (where silent grabs are restricted), install one of `gnome-screenshot`, `spectacle`, `grim`, or `scrot` so QASnapper can capture automatically.

## Project Structure

```text
QASnapper/
├── qasnapper/
│   ├── config.py               # Constants, fonts, colors, and sizing defaults
│   ├── models.py               # Shared dataclasses
│   ├── platform_utils.py       # DPI awareness, macOS permissions, OS guidance
│   ├── capture/
│   │   ├── screen.py           # Full-screen grab, Linux fallbacks, crop math
│   │   └── region_selector.py  # Fullscreen interactive crop overlay
│   ├── document/
│   │   ├── styling.py          # Hex-to-RGB and OOXML Heading 2 overrides
│   │   ├── preview_parser.py   # Extracts preview items from .docx files
│   │   └── service.py          # Document lifecycle (open/save/append/replace)
│   └── ui/
│       ├── toolbar.py          # File bar, actions, and font styling controls
│       ├── quick_look.py       # Attached scrollable preview & resize controls
│       ├── tour.py             # Interactive step-by-step guided tour popup
│       └── app.py              # Main application coordinator
├── tests/                      # Built-in unittest suite
├── qa_snapper_crop.py          # Backwards-compatible launcher script
├── pyproject.toml
└── requirements.txt
```

## Running Tests

```bash
python -m unittest discover -s tests -v
```

## Building a Standalone Executable

Developers can bundle QASnapper into a standalone app using [PyInstaller](https://pyinstaller.org/):

```bash
pip install pyinstaller
python -m PyInstaller --onefile --windowed --name QASnapper --collect-data docx qa_snapper_crop.py
```

The built binary is written to `dist/QASnapper.exe` on Windows (or `dist/QASnapper` on macOS/Linux). Note that `--collect-data docx` is required so `python-docx` template files are bundled.

## Contributing

Contributions, bug reports, and feature ideas are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for a quick guide to the codebase and workflow.

- **Repository:** https://github.com/Jaffar-Vali/QASnapper
- **Issues:** https://github.com/Jaffar-Vali/QASnapper/issues

## License

Released under the [MIT License](LICENSE) © 2026 [Jaffar-Vali](https://github.com/Jaffar-Vali).
