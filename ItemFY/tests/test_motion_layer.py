from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ItemFYMotionLayerChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = (ROOT / 'templates' / 'base.html').read_text(encoding='utf-8')
        cls.home = (ROOT / 'templates' / 'index.html').read_text(encoding='utf-8')
        cls.css = (ROOT / 'static' / 'motion-polish.css').read_text(encoding='utf-8')
        cls.js = (ROOT / 'static' / 'motion-polish.js').read_text(encoding='utf-8')

    def test_global_motion_assets_are_loaded_after_the_base_scripts(self):
        self.assertIn("filename='motion-polish.css'", self.base)
        self.assertIn("filename='motion-polish.js'", self.base)
        self.assertLess(self.base.index("filename='script.js'"), self.base.index("filename='motion-polish.js'"))

    def test_navigation_and_reduced_motion_are_defined(self):
        self.assertIn('@view-transition', self.css)
        self.assertIn('navigation: auto', self.css)
        self.assertIn('@media (prefers-reduced-motion: reduce)', self.css)
        self.assertIn("'(prefers-reduced-motion: reduce)'", self.js)

    def test_button_feedback_theme_wipe_and_scroll_progress_exist(self):
        for marker in ('.button-ripple', 'itemfy-shimmer', 'itemfy-theme-new', '.reading-progress', '.magnetic'):
            self.assertIn(marker, self.css)
        for marker in ('button-ripple', 'IntersectionObserver', 'updateProgress'):
            self.assertIn(marker, self.js)
        self.assertIn('startViewTransition', (ROOT / 'static' / 'script.js').read_text(encoding='utf-8'))

    def test_public_home_contains_real_product_sections_not_fake_metrics(self):
        for marker in ('id="como-funciona"', 'id="privacidade"', 'class="home-faq"', 'class="home-final-cta"'):
            self.assertIn(marker, self.home)
        self.assertNotRegex(self.home, r'\b(?:[0-9]{2,}|[0-9]+%)\s*(?:usuários|itens|matches|devoluções)')

    def test_public_home_anchor_targets_exist(self):
        ids = set(re.findall(r'\bid="([^"]+)"', self.home))
        links = re.findall(r'href="#([^"]+)"', self.home)
        for target in links:
            with self.subTest(target=target):
                self.assertIn(target, ids)

    def test_flat_mark_is_installed_and_originals_are_preserved(self):
        assets = ROOT / 'static' / 'assets'
        required = (
            'itemfy-icon-light.webp', 'itemfy-icon.webp', 'itemfy-mark.svg',
            'itemfy-icon-original-light.webp', 'itemfy-icon-original-dark.webp',
            'favicon-light.png', 'favicon-dark.png', 'og-itemfy.png',
        )
        for name in required:
            with self.subTest(name=name):
                self.assertTrue((assets / name).is_file())


if __name__ == '__main__':
    unittest.main()
