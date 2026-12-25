Download For Windows: https://github.com/Jaffar-Vali/QASnapper/releases/download/v1.0.0/QASnapper.exe

<img width="740" height="242" alt="image" src="https://github.com/user-attachments/assets/783e930d-f674-45ca-82fe-a1ace264192c" />


# QASnapper

A lightweight, always-on-top desktop tool for capturing QA test evidence directly into Word (`.docx`) documents—complete with DPI-aware region cropping, custom heading styling, image replacement, and an attached scrollable **Quick Look** preview panel.

## Features

- **Full Screen & Crop Snap:** Capture the full screen or drag to crop any region (with DPI-aware scaling so nothing looks zoomed or clipped on HiDPI displays).
- **Save & Open `.docx`:** Save even an empty document first, display the active filename right above the heading field, or open an existing `.docx` to continue appending directly into it.
- **Auto-Save:** Once a `.docx` file is saved or opened, every new capture and replacement saves directly into it (with unsaved-change protection if the file is locked in Word).
- **Replace Last:** Re-crop a region (or the full screen) to replace only the last image in place—preserving headings, surrounding text, and aspect ratio.
- **Heading Font, Size & Color:** Pick font family, size (`8–72 pt`), quick color presets, or any custom color from the native color picker. Styles apply cleanly to each snap without auto-numbering.
- **Quick Look Preview:** Toggle a scrollable mini preview panel docked right beneath the toolbar, with `−` / `+` resize controls and live updates after each capture or replacement.
- **Clear Heading Toggle:** Checkbox beside **Quick Look** (checked by default) to automatically clear the heading after each snap, or uncheck it to reuse and edit part of the same heading.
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

1. *(Optional)* Click **Save .docx** to create an empty evidence document, or **Open** to append to an existing `.docx`.
2. Enter a **Step Heading** (optional) and pick your **Font**, **Size**, and **Color**.
3. Click **Full Screen** (or press `Enter`) or **Crop Snap** to capture.
4. Made a mistake? Click **Replace Last** to re-crop and overwrite the last image in place.
5. Click **Quick Look** to inspect the document directly below the toolbar and use **− / +** to resize the preview.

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
