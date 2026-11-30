# Project conventions

Seongjin Park's static Quarto site; domain https://seongjinpark.com.
Repository: https://github.com/byseon/seongjinpark.com.

Read README.md and maintenance/content-pipeline.md before editing content.

- Keep the site static and self-contained; no CMS or database.
- Do not invent CV, research, project results, or personal biography.
- Preserve existing note bodies unless the user requests editorial changes.
- Notes may be English or Korean independently of the UI language.
- Keep legacy research/tools URLs (`publications.html`, `software.html`).
- Quarto uses `theme: none`; ordinary CSS and shared includes own the layout.
- Latin uses system fonts and Georgia; Hangul uses the approved self-hosted NanumSquareRound Regular/Bold. Keep its license with the font files. No external JavaScript dependencies.
- Music displays the Spotify artist player immediately, without an intermediate load button or autoplay.
- Keep email obfuscated with `[at]`, without a mailto link.
- Generated research/tools/note listings/Photo must be changed at their data source.
- Preserve approved branding assets; do not substitute a similar font.
- Never modify original camera files. Web photo derivatives live in assets/photos/.
- Build, test, and provide local review before any commit, push, or deployment.

Validation: `python3 -m unittest discover -s tests -v`, `quarto render`, then
`python3 scripts/check_site.py`. Browser-test meaningful interactive changes.
