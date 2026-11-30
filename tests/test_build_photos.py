import importlib.util
import json
import tempfile
import shutil
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('build_photos', ROOT / 'scripts/build_photos.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class PhotoTests(unittest.TestCase):
    def test_real_photo_metadata_and_responsive_dimensions(self):
        photos = mod.read_photos(ROOT)
        self.assertEqual(len(photos), 8)
        neon = next(p for p in photos if p['slug'] == 'neon')
        self.assertEqual(neon['small_width'], 600)
        rendered = mod.render_photos(photos)
        self.assertIn('assets/photos/neon-900.jpg 600w, assets/photos/neon.jpg 1200w', rendered)
        self.assertEqual(rendered.count('class="photo-item wide"'), 2)
        self.assertIn('8 photographs', rendered)

    def test_unsafe_slugs_rejected_before_file_access(self):
        for slug in ['../private', 'a/b', 'hello"onclick=', 'UPPER', '']:
            with self.subTest(slug=slug), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                (root / 'content').mkdir()
                (root / 'content/photos.json').write_text(json.dumps([dict(slug=slug, filename='X', alt='A', width=100, height=100)]))
                with self.assertRaisesRegex(ValueError, 'slug'):
                    mod.read_photos(root)

    def test_invalid_dimensions_and_missing_files_fail_loudly(self):
        p = dict(slug='missing', filename='X', alt='A', width=0, height=100)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'content').mkdir()
            source = root / 'content/photos.json'
            source.write_text(json.dumps([p]))
            with self.assertRaisesRegex(ValueError, 'dimensions'):
                mod.read_photos(root)
            p['width'] = 100
            source.write_text(json.dumps([p]))
            with self.assertRaisesRegex(ValueError, 'Missing photo'):
                mod.read_photos(root)

    def test_actual_dimensions_duplicate_slugs_and_internal_reference_are_validated(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'content').mkdir()
            (root / 'assets/photos').mkdir(parents=True)
            for filename in ['night.jpg', 'night-900.jpg']:
                shutil.copyfile(ROOT / 'assets/photos' / filename, root / 'assets/photos' / filename)
            source = root / 'content/photos.json'
            p = dict(slug='night', filename='DSCF1667', alt='Stars', width=1799, height=1200)
            source.write_text(json.dumps([p]))
            with self.assertRaisesRegex(ValueError, 'do not match'):
                mod.read_photos(root)
            p['width'] = 1800
            source.write_text(json.dumps([p, p]))
            with self.assertRaisesRegex(ValueError, 'Duplicate'):
                mod.read_photos(root)
            p['filename'] = ''
            source.write_text(json.dumps([p]))
            with self.assertRaisesRegex(ValueError, 'filename'):
                mod.read_photos(root)

    def test_photo_copy_is_escaped_in_text_and_attributes(self):
        photo = dict(slug='safe', filename='"<A>', alt='<script>x</script>', width=1800, height=1200, small_width=900, light=False, wide=False)
        output = mod.render_photos([photo])
        self.assertNotIn('<script>', output)
        self.assertIn('&lt;script&gt;x&lt;/script&gt;', output)
        self.assertIn('aria-label="Enlarge photograph: &lt;script&gt;x&lt;/script&gt;"', output)
        self.assertNotIn('data-caption', output)
        self.assertNotIn('<figcaption', output)
        self.assertNotIn('&quot;&lt;A&gt;', output)
        self.assertIn('1 photograph', output)

    def test_real_camera_filenames_remain_metadata_not_public_markup(self):
        photos = mod.read_photos(ROOT)
        output = mod.render_photos(photos)
        for photo in photos:
            self.assertNotIn(photo['filename'], output)
            self.assertIn('aria-label="Enlarge photograph: ' + mod.escape(photo['alt']) + '"', output)
            self.assertIn('alt="' + mod.escape(photo['alt']) + '"', output)
        self.assertNotIn('data-caption', output)
        self.assertNotIn('<figcaption', output)

    def test_zero_photos_has_accessible_empty_state(self):
        output = mod.render_photos([])
        self.assertIn('No photographs yet.', output)
        self.assertIn('0 photographs', output)
        self.assertNotIn('class="photo-item', output)

if __name__ == '__main__':
    unittest.main()
