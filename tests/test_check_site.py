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

    def test_local_parent_escape_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            with self.assertRaises(ValueError):
                mod.local_target('../private.txt', root/'index.html', root)

if __name__ == '__main__':
    unittest.main()
