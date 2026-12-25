# Contributing to QASnapper

Thanks for wanting to improve **QASnapper**! The codebase is split into small, focused modules so you can update one piece without touching the rest.

## Where to Make Changes

| Goal | File(s) |
| --- | --- |
| Change default fonts, colors, button labels, or sizes | `qasnapper/config.py` |
| Change screenshot capture, Linux fallbacks, or crop scaling | `qasnapper/capture/screen.py`, `qasnapper/capture/region_selector.py` |
| Change `.docx` formatting or add export formats | `qasnapper/document/styling.py`, `qasnapper/document/service.py` |
| Adjust how Quick Look parses or renders `.docx` content | `qasnapper/document/preview_parser.py`, `qasnapper/ui/quick_look.py` |
| Update toolbar layout or font controls | `qasnapper/ui/toolbar.py` |
| Change OS permissions or DPI behavior | `qasnapper/platform_utils.py` |

## Development Setup

```bash
git clone https://github.com/Jaffar-Vali/QASnapper.git
cd QASnapper
python -m venv .venv
# Windows: .venv\Scripts\activate | macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## Running Checks

```bash
python -m compileall -q qasnapper tests qa_snapper_crop.py
python -m unittest discover -s tests -v
```

## Submitting a Pull Request

1. Fork the repository and create a branch from `main`.
2. Keep changes focused and add or update unit tests in `tests/`.
3. Make sure all tests pass locally.
4. Open a Pull Request describing what changed and why.
