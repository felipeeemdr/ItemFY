from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


def contrast_ratio(foreground: str, background: str) -> float:
    def luminance(value: str) -> float:
        value = value.lstrip('#')
        channels = [int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        linear = [channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4 for channel in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
    high, low = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (high + 0.05) / (low + 0.05)


class ItemFYDesignSystemChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design = (ROOT / 'DESIGN.md').read_text(encoding='utf-8')
        cls.css = (ROOT / 'static' / 'brand-system.css').read_text(encoding='utf-8')
        cls.base = (ROOT / 'templates' / 'base.html').read_text(encoding='utf-8')

    def test_both_themes_meet_body_text_contrast_on_primary_surfaces(self):
        pairs = [
            ('#171A16', '#F3F0E8'),
            ('#465047', '#F3F0E8'),
            ('#5F685F', '#FFFEFA'),
            ('#A83B13', '#FFE3D4'),
            ('#1C120D', '#F66B32'),
            ('#F5F5F5', '#101010'),
            ('#C6C6C6', '#101010'),
            ('#A5A5A5', '#191919'),
            ('#FF8A32', '#3A2417'),
            ('#1C120D', '#FF6B00'),
        ]
        for foreground, background in pairs:
            with self.subTest(foreground=foreground, background=background):
                self.assertGreaterEqual(contrast_ratio(foreground, background), 4.5)

    def test_design_contract_documents_both_themes_and_type_families(self):
        for marker in ('light:', 'dark:', 'Space Grotesk', 'DM Sans', 'prefers-reduced-motion', '4.5:1'):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.design)

    def test_brand_layer_loads_after_base_stylesheet(self):
        base_css = self.base.index("filename='style.css'")
        brand_css = self.base.index("filename='brand-system.css'")
        self.assertLess(base_css, brand_css)

    def test_brand_layer_has_reduced_motion_and_independent_dark_palette(self):
        self.assertIn('body[data-theme="dark"]', self.css)
        self.assertIn('@media (prefers-reduced-motion: reduce)', self.css)
        self.assertIn('--page: #101010', self.css)
        self.assertIn('--page: #F3F0E8', self.css)

    def test_theme_uses_distinctive_font_pairing(self):
        self.assertIn('Space+Grotesk', self.base)
        self.assertIn('DM+Sans', self.base)
        self.assertIn("--display: 'Space Grotesk'", self.css)


if __name__ == '__main__':
    unittest.main()
