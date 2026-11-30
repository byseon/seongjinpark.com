import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('check_site', ROOT / 'scripts/check_site.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class StaticAuditTests(unittest.TestCase):
    def test_nested_encoded_root_links_and_queries(self):
        with tempfile.TemporaryDirectory() as d:
            output = Path(d)
            page = output / 'notes/post/index.html'
            page.parent.mkdir(parents=True)
            (output / 'image file.jpg').touch()
            page.write_text('<body><h1>Note</h1><img src="../../image%20file.jpg?v=1"><a href="/image%20file.jpg#detail">Image</a><a href="https://example.com/a">Remote</a><a href="#note">Local anchor</a></body>')
            parser, errors = mod.inspect_page(page, output)
            self.assertEqual(errors, [])
            self.assertEqual(parser.visible_h1_count, 1)

    def test_missing_local_file_and_srcset_variant_are_reported(self):
        with tempfile.TemporaryDirectory() as d:
            output = Path(d)
            page = output / 'index.html'
            (output / 'large.jpg').touch()
            page.write_text('<body><h1>Home</h1><img src="large.jpg" srcset="small.jpg 600w, large.jpg 1200w"><a href="missing.html">Missing</a></body>')
            _, errors = mod.inspect_page(page, output)
            self.assertEqual(len(errors), 2)
            self.assertTrue(any('small.jpg' in error for error in errors))
            self.assertTrue(any('missing.html' in error for error in errors))

    def test_replaced_quarto_title_is_excluded_only_for_content_index(self):
        parser = mod.PageParser()
        parser.feed('<body class="content-index"><header id="title-block-header"><h1>Photo</h1></header><main><h1>Photo</h1></main></body>')
        self.assertEqual(parser.visible_h1_count, 1)
        parser = mod.PageParser()
        parser.feed('<body><header id="title-block-header"><h1>A note</h1></header><main><h1>Duplicate</h1></main></body>')
        self.assertEqual(parser.visible_h1_count, 2)

    def test_escaped_shortcode_and_placeholder_are_detected(self):
        with tempfile.TemporaryDirectory() as d:
            output = Path(d)
            page = output / 'index.html'
            page.write_text('<h1>Home</h1>{{&lt; include x.html &gt;}}<p>Sample entry</p>')
            _, errors = mod.inspect_page(page, output)
            self.assertTrue(any('unresolved' in error for error in errors))
            self.assertTrue(any('prototype' in error for error in errors))

    def test_recent_note_links_record_empty_duplicate_anchor(self):
        parser = mod.PageParser()
        parser.feed('<a class="note-entry" href="note.html"><h3>Real title</h3><p>Summary</p></a><p><a class="note-entry" href="note.html"></a></p>')
        self.assertEqual(len(parser.note_links), 2)
        self.assertEqual(parser.note_links[0]['text'], 'Real titleSummary')
        self.assertEqual(parser.note_links[1]['text'], '')

    def test_audit_rejects_draft_outputs_and_sitemap_but_accepts_clean_empty_site(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'publications.yml').write_text('[]')
            (root / 'index.qmd').write_text('Home')
            draft = root / 'notes/unconfirmed/index.qmd'
            draft.parent.mkdir(parents=True)
            draft.write_text('---\ntitle: Unconfirmed\ndate: 2026-11-29\ndraft: true\n---\nOriginal body\n')
            output = root / 'docs'
            (output / 'notes/unconfirmed').mkdir(parents=True)
            (output / 'index.html').write_text('<h1>Home</h1>')
            (output / 'notes/unconfirmed/index.html').write_text('<h1>Unconfirmed</h1>')
            (output / 'notes/unconfirmed/index.qmd').write_text(draft.read_text())
            (output / 'sitemap.xml').write_text('<url>https://example.com/notes/unconfirmed/index.html</url>')
            issues, _, _ = mod.audit(root)
            self.assertEqual(len(issues), 3)
            self.assertTrue(any('sitemap' in issue for issue in issues))
            from prune_drafts import prune
            self.assertEqual(len(prune(root)), 2)
            self.assertEqual(prune(root), [])
            self.assertIn('Original body', draft.read_text())
            (output / 'sitemap.xml').write_text('')
            self.assertEqual(mod.audit(root), ([], 1, 0))

    def test_css_versions_follow_content_and_preserve_nested_links(self):
        import hashlib
        from prune_drafts import version_stylesheets
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            output = root / 'docs'
            nested = output / 'notes/index.html'
            nested.parent.mkdir(parents=True)
            light = output / 'styles.css'
            dark = output / 'styles-dark.css'
            light.write_text('body{color:black}')
            dark.write_text('body{color:white}')
            home = output / 'index.html'
            home.write_text('<link rel="stylesheet" href="styles.css?v=old"><link rel="stylesheet" href="/styles-dark.css">')
            nested.write_text('<link href="../styles.css?mode=screen&amp;v=stale#theme" rel="stylesheet"><link rel="stylesheet" href="https://example.com/styles.css"><a href="../styles.css">Download</a><link rel="stylesheet" href="../other.css">')
            light_hash = hashlib.sha256(light.read_bytes()).hexdigest()[:12]
            dark_hash = hashlib.sha256(dark.read_bytes()).hexdigest()[:12]
            self.assertEqual(len(version_stylesheets(root)), 2)
            self.assertIn(f'href="styles.css?v={light_hash}"', home.read_text())
            self.assertIn(f'href="/styles-dark.css?v={dark_hash}"', home.read_text())
            self.assertIn(f'../styles.css?mode=screen&amp;v={light_hash}#theme', nested.read_text())
            self.assertIn('href="https://example.com/styles.css"', nested.read_text())
            self.assertIn('<a href="../styles.css">', nested.read_text())
            self.assertIn('href="../other.css"', nested.read_text())
            self.assertEqual(version_stylesheets(root), [])
            light.write_text('body{color:navy}')
            updated_hash = hashlib.sha256(light.read_bytes()).hexdigest()[:12]
            self.assertNotEqual(light_hash, updated_hash)
            self.assertEqual(len(version_stylesheets(root)), 2)
            self.assertNotIn(light_hash, home.read_text())
            self.assertIn(updated_hash, nested.read_text())
            self.assertIn(dark_hash, home.read_text())
            self.assertEqual(version_stylesheets(root), [])

    def test_local_parent_escape_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            with self.assertRaises(ValueError):
                mod.local_target('../private.txt', root/'index.html', root)

if __name__ == '__main__':
    unittest.main()
