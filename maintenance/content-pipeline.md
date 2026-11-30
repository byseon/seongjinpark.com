# Maintaining the content indexes

Run `python3 scripts/build_content.py` from the repository root before rendering.
The Quarto project can also run this command as its `pre-render` hook. The script
uses only the Python standard library and only writes files whose content has
changed.

Edit these sources:

- `publications.yml`: the complete research list, using **JSON-formatted YAML**.
  JSON is a YAML subset and lets this site avoid an additional parser dependency.
  Each record needs a unique Scholar `id`, `title`, `authors`, `venue`, numeric
  `year`, `kind`, and HTTPS `scholar_url`. Optional `doi` and `pdf` fields must
  also be HTTPS URLs. `**Name**` in authors marks an emphasized author.
- `content/tools.json`: ordered tool cards. The first two appear on the home page.
  Each card supplies `name`, `language`, `description`, `description_ko`, and
  an HTTPS `url`. The order reflects the chosen editorial priority, not a
  measured ranking of repository popularity.
- `notes/<folder>/index.qmd`: the note itself and its frontmatter. Folder names
  need not match the date; sorting uses the frontmatter `date`.

The generator owns `publications.qmd`, `software.qmd`, `notes/index.qmd`,
`includes/recent-notes.html`, and `includes/featured-tools.html`. The recent-note include uses a fenced raw HTML block so Pandoc preserves block
elements inside the linked cards without creating an extra empty link. Edit the sources
above rather than those generated files. Historical URLs remain unchanged.

## A new note

```yaml
---
title: "A short experiment with speech boundaries"
date: "2026-11-29"
lang: en
body-classes: note-page
description: "The question, what I tried, and what happened."
categories: [experiment, phonetics]
---
```

Use `lang: ko` for a Korean note. A note can be in either language regardless of
the selected interface language; the site does not generate translations of
note content. The language filter uses this `lang` metadata. Defaults to `en`
when omitted. Use `draft: true` to keep an unfinished note out of the indexes;
Quarto's own draft handling must also remain enabled for publication.

The dependency-free parser accepts plain, single-quoted or double-quoted scalar
metadata, inline category lists, indented scalar lists, and `>` / `|` multiline
strings. It rejects unsupported nested metadata rather than silently dropping
it. Use JSON arrays for complex punctuation in data files; keep note frontmatter
simple. Note bodies may use ordinary Quarto Markdown and code blocks.

## Research provenance

`content/research-provenance.json` records the checked date, source profile, and
profile count for the November 29, 2026 import. Each publication retains its
individual provenance. The source profile showed 24 works, including journal
articles, conference papers, talks/abstracts, and one thesis. Classification does
not equate an abstract in a journal supplement with a full journal article.
The generator does not scrape Scholar or invent identifiers at build time.

## Checks

```sh
python3 -m unittest discover -s tests -v
python3 scripts/build_content.py
quarto render
```

Content indexes are static HTML and remain readable without JavaScript. Client
JavaScript progressively reveals the language and research filters. Existing
note bodies are preserved; the renewal changes their shared presentation.

## Adding a photograph

The Photo page is generated from `content/photos.json`. All builds use only
checked-in, web-ready JPEGs in `assets/photos/`; the original camera files and
external photo volume are never needed for rendering.

1. Export an image as `assets/photos/<slug>.jpg` with its original composition
   and orientation. Use a lowercase slug with optional hyphens, such as
   `evening-light`. A longest edge around 1800 pixels is enough for the current
   layout. Export in sRGB and remove location/private camera metadata.
2. Add a smaller version named `<slug>-900.jpg`, with the same aspect ratio and
   a longest edge around 900 pixels. The `-900` suffix is a filename convention;
   the build reads actual dimensions, so a portrait variant may be 600px wide.
3. Append a record to the ordered JSON array:

   ```json
   {
     "slug": "evening-light",
     "filename": "DSCF1234",
     "alt": "Birds above the water at sunset",
     "width": 1800,
     "height": 1200,
     "wide": true,
     "light": false
   }
   ```

   `width` and `height` must match the full JPEG. `filename` is an internal
   reference for finding the original image; it is not rendered as a caption,
   lightbox label, or accessibility label. Do not store a private filesystem path
   in this field. `alt` describes the photograph and supplies its accessible
   enlarge-link label.
   `wide: true` spans both gallery columns. `light: true` selects dark watermark
   lettering for a bright background; the site's display logic may refine the
   contrast after the image loads. Photos are displayed in array order.
4. Run `python3 scripts/build_content.py`. It calls `build_photos.py` and updates
   `photo.qmd`; do not edit the generated page directly. A missing derivative,
   unsafe slug, mismatched dimensions, or duplicate slug fails the build with a
   descriptive error. An empty array produces a valid empty gallery.

The generator never modifies JPEG files. The `© SEON:` mark is displayed by the
website and its enlarged viewer; it is not permanently burned into the image
pixels. The static source remains usable without the JavaScript lightbox.

After rendering, run `python3 scripts/check_site.py`. This audits every source
page's output, local `href`/`src`/`srcset` targets (including nested paths), page
headings, the research record inventory, and leftover prototype copy or Quarto
shortcodes. It performs no network requests.

## Withheld notes

The four pre-existing February 2026 notes are marked `draft: true` because the
owner has not confirmed them as personally authored. Their bodies remain intact
for review. Do not publish them automatically or turn them into sample posts.

`draft: true` excludes a note from all generated listings. Quarto uses
`draft-mode: gone` to omit it from the sitemap, and the post-render
`prune_drafts.py` hook removes its rendered HTML and any copied QMD source.
The static audit rejects leftover draft output or sitemap links. Remove the
draft flag only when the owner wants that specific note published. If no notes
are published, the home page omits the recent-notes section and Notes shows a
short empty state. The recent-notes include owns the entire home work section.

The same post-render hook adds a content-hash `v` query to local `styles.css`
and `styles-dark.css` stylesheet links. The filenames stay unchanged; the
version changes only when the CSS bytes change, so returning browsers load
updated typography and layout without a manual cache reset.

## Patents

`content/patents.json` stores verified patents separately from the Scholar
publication inventory. Each entry has a stable `id`, display `number`, `title`,
`inventors` list, `assignee`, ISO `issued` date, and HTTPS `uspto_url` /
`justia_url` sources. The Research page shows patents above Publications;
patents are not included in the publication count, search, or category filters.
Verify dates and inventor/assignee details against the official patent record
before adding an entry.
