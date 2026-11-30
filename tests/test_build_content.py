import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('build_content', ROOT / 'scripts/build_content.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class ContentTests(unittest.TestCase):
    def test_research_preserves_all_records_and_categories(self):
        records = mod.read_publications(ROOT / 'publications.yml')
        rendered = mod.render_research(records)
        self.assertEqual(len(records), 24)
        for p in records:
            self.assertEqual(rendered.count('data-publication="' + p['id'] + '"'), 1)
        self.assertIn('Talks &amp; abstracts', rendered)
        self.assertIn('id="research-count"', rendered)

    def test_html_and_attributes_are_escaped_without_losing_author_emphasis(self):
        p = dict(id='test', title='<script>bad()</script>', authors='**Seongjin Park** & <x>', venue='"Journal"', year=2026, kind='Journal articles', scholar_url='https://example.com/?a=1&b=2')
        output = mod.render_research([p])
        self.assertNotIn('<script>bad()', output)
        self.assertIn('&lt;script&gt;bad()', output)
        self.assertIn('<strong>Seongjin Park</strong> &amp; &lt;x&gt;', output)
        self.assertIn('href="https://example.com/?a=1&amp;b=2"', output)

    def test_rejects_unsafe_links_and_duplicate_ids(self):
        p = dict(id='x', title='One', authors='A', venue='B', year=2026, kind='Journal articles', scholar_url='https://example.com')
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'publications.yml'
            f.write_text(json.dumps([p, p]))
            with self.assertRaisesRegex(ValueError, 'Duplicate'):
                mod.read_publications(f)
            p['scholar_url'] = 'javascript:alert(1)'
            f.write_text(json.dumps([p]))
            with self.assertRaisesRegex(ValueError, 'https'):
                mod.read_publications(f)

    def test_note_metadata_languages_categories_and_multiline(self):
        text = '''---
title: "A note: with punctuation"
date: 2026-11-29
lang: ko
categories:
  - reading
  - "speech science"
description: >-
  A first line.
  A second line.
---
본문은 유지됩니다.
'''
        meta, body = mod.parse_frontmatter(text)
        self.assertEqual(meta['lang'], 'ko')
        self.assertEqual(meta['categories'], ['reading', 'speech science'])
        self.assertEqual(meta['description'], 'A first line. A second line.')
        self.assertEqual(body, '본문은 유지됩니다.\n')
        html = mod.note_entry(dict(meta, url='/notes/new/index.html'))
        self.assertIn('data-note-lang="ko"', html)
        self.assertIn('lang="ko"', html)
        self.assertNotIn('본문은', html)

    def test_future_note_additions_sort_by_metadata_date_and_encode_path(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for slug, date, language in [('old-folder', '2026-12-02', 'ko'), ('new folder', '2026-11-01', 'en')]:
                p = root / 'notes' / slug / 'index.qmd'
                p.parent.mkdir(parents=True)
                p.write_text(f'---\ntitle: {slug}\ndate: {date}\nlang: {language}\ncategories: [reading, "speech science"]\n---\nBody\n')
            notes = mod.read_notes(root)
            self.assertEqual([n['date'] for n in notes], ['2026-12-02', '2026-11-01'])
            self.assertEqual(notes[1]['url'], '/notes/new%20folder/index.html')
            self.assertEqual(notes[0]['categories'], ['reading', 'speech science'])

    def test_drafts_are_excluded_and_missing_language_defaults_to_english(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for slug, draft in [('published', ''), ('draft', 'draft: true\n')]:
                p = root / 'notes' / slug / 'index.qmd'
                p.parent.mkdir(parents=True)
                p.write_text(f'---\ntitle: {slug}\ndate: 2026-11-29\n{draft}---\nBody\n')
            notes = mod.read_notes(root)
            self.assertEqual(len(notes), 1)
            self.assertEqual(notes[0]['lang'], 'en')

    def test_invalid_language_or_date_is_rejected_with_no_silent_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = root / 'notes' / 'invalid' / 'index.qmd'
            p.parent.mkdir(parents=True)
            p.write_text('---\ntitle: Invalid\ndate: 2026-02-30\nlang: en\n---\nBody\n')
            with self.assertRaises(ValueError):
                mod.read_notes(root)
            p.write_text('---\ntitle: Invalid\ndate: 2026-02-28\nlang: xx\n---\nBody\n')
            with self.assertRaisesRegex(ValueError, 'lang must be'):
                mod.read_notes(root)

    def test_empty_notes_page_is_visible_without_javascript_or_filters(self):
        page = mod.render_notes([])
        self.assertIn('No notes published yet.', page)
        self.assertIn('아직 공개한 글이 없습니다.', page)
        self.assertNotIn('data-note-language', page)
        self.assertNotIn('hidden', page)

    def test_home_omits_recent_section_until_notes_exist(self):
        tools = json.loads((ROOT / 'content/tools.json').read_text())
        empty = mod.render_home_work([], tools)
        self.assertNotIn('From the notebook', empty)
        self.assertNotIn('/notes/', empty)
        self.assertIn('class="software-grid"', empty)
        self.assertEqual(empty.count('class="software-card tool"'), 2)
        notes = [dict(title='Verified note', date='2026-11-29', lang='en', url='/notes/verified/index.html')]
        published = mod.render_home_work(notes, tools)
        self.assertIn('From the notebook', published)
        self.assertEqual(published.count('class="entry note-entry"'), 1)
        self.assertIn('Verified note', published)

    def test_tool_cards_escape_copy_and_validate_link(self):
        tool = dict(name='<Example>', language='Python', description='A & B', description_ko='테스트', url='https://example.com')
        output = mod.tool_card(tool)
        self.assertIn('&lt;Example&gt;', output)
        self.assertIn('A &amp; B', output)
        tool['url'] = 'data:text/html,test'
        with self.assertRaises(ValueError):
            mod.tool_card(tool)

    def test_all_generated_page_links_and_source_content_are_real(self):
        mod.build(ROOT)
        notes = mod.read_notes(ROOT)
        published_urls = {note['url'] for note in notes}
        for draft in mod.draft_note_paths(ROOT):
            self.assertNotIn('/' + draft.relative_to(ROOT).with_suffix('.html').as_posix(), published_urls)
        notes_page = (ROOT / 'notes/index.qmd').read_text()
        for note in notes:
            self.assertIn(note['url'], notes_page)
        for page in ['publications.qmd', 'software.qmd', 'notes/index.qmd']:
            text = (ROOT / page).read_text()
            self.assertNotIn('Sample entry', text)
            self.assertNotIn('href="#"', text)
        featured = (ROOT / 'includes/featured-tools.html').read_text()
        self.assertIn('phonetics_scripts', featured)
        self.assertIn('proficiency_judgment', featured)
        self.assertNotIn('claude-deliberate', featured)

if __name__ == '__main__':
    unittest.main()
