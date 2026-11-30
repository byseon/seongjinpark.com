# Seongjin Park — personal website

Static Quarto website for research, notes, tools, music, and photography.
Existing research and tools URLs remain `publications.html` and `software.html`.

## Local review

Requires Quarto and Python 3; the content generators use only the standard library.

```sh
quarto render
python3 -m unittest discover -s tests -v
python3 scripts/check_site.py
python3 -m http.server 65042 --bind 127.0.0.1 --directory docs
```

Open http://localhost:65042. Rendering writes local files only. Review before
committing, pushing, or publishing; those steps are deliberately separate.
The existing GitHub Pages setup serves `docs/` on `main`.

## Updating content

See [the content guide](maintenance/content-pipeline.md) for field definitions,
examples, and photo export instructions.

| Content | Edit |
| --- | --- |
| Notes, experiments, paper reading notes | `notes/<date-title>/index.qmd` |
| Publications | `publications.yml` (JSON-format YAML) |
| Tools and their display order | `content/tools.json` |
| Photo selection and captions | `content/photos.json` |
| Photo derivatives | `assets/photos/` |
| Music introduction and Spotify artist | `music.qmd` |
| Bio, contact, CV page | `about.qmd`, `contact.qmd`, `cv.qmd` |
| CV PDF | `cv/CV.pdf` |

`quarto render` regenerates research, tools, note indexes, homepage lists, and
Photo automatically. Do not edit generated pages instead of their data sources.
Use `lang: en` or `lang: ko` per note and `body-classes: note-page` for its layout.
English is the default UI; the EN/KO switch changes interface copy without
translating authored notes or research titles. No CMS is required.

## Design and media

`includes/header.html` and `includes/footer.html` provide the shared shell.
`theme: none` in `_quarto.yml` intentionally disables Bootstrap styling;
`styles.css` and `styles-dark.css` are ordinary CSS. System sans-serif body text
and Georgia headings cover Latin text. Korean uses self-hosted NanumSquareRound
Regular/Bold with its license in `assets/fonts/nanum-square-round/`; no remote
font requests are needed. `assets/site.js` implements theme,
interface language, filters, and the photo dialog. Music embeds the Spotify artist
player directly, without an intermediate load button or autoplay.

The approved Claude C-design assets are in `assets/branding/seon/`: six SVG and
six PNG exports (logo/watermark × navy/white/black). The photo overlay uses the
watermark shape with white/black chosen from the image underneath. Original
photographs are unchanged: the mark is a display overlay, not baked into JPEGs.
Web derivatives omit EXIF metadata and retain the original composition.

## Verification and publication

The tests exercise content parsing, escaping, validation, photo dimensions, and
built HTML auditing. `check_site.py` checks local links, assets, page headings,
and research inventory. UI changes also need browser checks at desktop/mobile
sizes, with EN/KO and light/dark modes, keyboard navigation, and the photo viewer.

Publication is a separate, explicitly approved action. No credentials or private
photo volume paths are needed to build the site.

Content and photography © Seongjin Park.
