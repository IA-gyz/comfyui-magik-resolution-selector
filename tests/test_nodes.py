"""Unit tests for the Magik Resolution Selector backend (nodes.py).

Pure stdlib (unittest) — no ComfyUI import needed, since nodes.py only
depends on `math`. Run from the pack directory with:

    python -m unittest discover -s tests -v

or directly:

    python tests/test_nodes.py
"""

import importlib.util
import unittest
from pathlib import Path

_PACK_ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "magik_resolution_nodes", _PACK_ROOT / "nodes.py"
)
nodes = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nodes)

RS = nodes.MagikResolutionSelector
TWO = nodes.MagikTwoResolutionsSelector
THREE = nodes.MagikThreeResolutionsSelector


class TestComputeResolution(unittest.TestCase):
    """Pins the verified examples documented in README.md / nodes.py."""

    README_EXAMPLES = [
        ("9:16 (Portrait Widescreen)", 0.2, 32, (320, 608)),
        ("16:9 (Widescreen)", 0.2, 32, (608, 320)),
        ("1:1 (Square)", 0.2, 32, (448, 448)),
        ("9:16 (Portrait Widescreen)", 0.2, 8, (336, 600)),
        ("3:2 (Landscape Photo)", 1.0, 32, (1216, 832)),
        ("2.35:1 (Anamorphic Widescreen)", 1.0, 64, (1536, 640)),
    ]

    def test_readme_examples(self):
        for asp, mp, multiple, expected in self.README_EXAMPLES:
            with self.subTest(asp=asp, mp=mp, multiple=multiple):
                self.assertEqual(RS.compute_resolution(asp, mp, multiple), expected)

    def test_bankers_rounding(self):
        # 1:1 at 0.01 MP -> ideal 100x100; 100/8 = 12.5 -> python round -> 12 -> 96
        self.assertEqual(RS.compute_resolution("1:1 (Square)", 0.01, 8), (96, 96))

    def test_all_presets_snap_to_exact_multiples(self):
        for asp in nodes.ASPECT_RATIOS:
            for mp, multiple in [(0.2, 32), (1.0, 64), (0.01, 8), (16.0, 1)]:
                with self.subTest(asp=asp, mp=mp, multiple=multiple):
                    w, h = RS.compute_resolution(asp, mp, multiple)
                    self.assertEqual(w % multiple, 0)
                    self.assertEqual(h % multiple, 0)
                    self.assertGreaterEqual(w, multiple)
                    self.assertGreaterEqual(h, multiple)

    def test_multiple_is_clamped_to_at_least_one(self):
        self.assertEqual(RS.compute_resolution("1:1 (Square)", 0.04, 0),
                         RS.compute_resolution("1:1 (Square)", 0.04, 1))

    def test_negative_megapixels_clamped_to_zero(self):
        w, h = RS.compute_resolution("1:1 (Square)", -1.0, 32)
        self.assertEqual((w, h), (32, 32))  # one multiple, the minimum

    def test_unknown_preset_raises(self):
        with self.assertRaises(ValueError):
            RS.compute_resolution("nope", 1.0, 32)


class TestMultiResolutionNodes(unittest.TestCase):
    """Two/Three variants delegate to the base math with a shared asp."""

    def test_two_resolutions(self):
        self.assertEqual(
            TWO().select("16:9 (Widescreen)", 0.5, 16, 1.0, 32),
            (944, 528, 1344, 736),
        )

    def test_three_resolutions(self):
        self.assertEqual(
            THREE().select("9:16 (Portrait Widescreen)", 0.2, 32, 0.5, 32, 1.0, 64),
            (320, 608, 544, 928, 768, 1344),
        )

    def test_same_preset_shared_across_resolutions(self):
        # Identical config on every resolution -> identical pairs.
        self.assertEqual(
            TWO().select("1:1 (Square)", 0.2, 32, 0.2, 32),
            (448, 448, 448, 448),
        )


class TestRegistrationContracts(unittest.TestCase):
    """Input/output schemas and registration mappings stay consistent."""

    def test_node_mappings_consistent(self):
        self.assertEqual(
            set(nodes.NODE_CLASS_MAPPINGS), set(nodes.NODE_DISPLAY_NAME_MAPPINGS)
        )
        self.assertEqual(
            nodes.NODE_DISPLAY_NAME_MAPPINGS,
            {
                "MagikResolutionSelector": "Magik Resolution Selector",
                "MagikTwoResolutionsSelector": "Magik Two Resolutions Selector",
                "MagikThreeResolutionsSelector": "Magik Three Resolutions Selector",
            },
        )
        for cls in nodes.NODE_CLASS_MAPPINGS.values():
            self.assertIsInstance(cls.DESCRIPTION, str)
            self.assertTrue(cls.DESCRIPTION)

    def test_single_selector_contract(self):
        required = RS.INPUT_TYPES()["required"]
        self.assertEqual(list(required), ["asp", "megapixels", "multiple"])
        self.assertEqual(RS.RETURN_TYPES, ("INT", "INT"))
        self.assertEqual(RS.RETURN_NAMES, ("width", "height"))
        self.assertEqual(RS.FUNCTION, "select")
        self.assertEqual(RS.CATEGORY, "Magik")

    def test_two_selector_contract(self):
        required = TWO.INPUT_TYPES()["required"]
        self.assertEqual(
            list(required),
            ["asp", "megapixels_1", "multiple_1", "megapixels_2", "multiple_2"],
        )
        self.assertEqual(TWO.RETURN_TYPES, ("INT",) * 4)
        self.assertEqual(
            TWO.RETURN_NAMES,
            ("width_1", "height_1", "width_2", "height_2"),
        )

    def test_three_selector_contract(self):
        required = THREE.INPUT_TYPES()["required"]
        self.assertEqual(
            list(required),
            ["asp",
             "megapixels_1", "multiple_1",
             "megapixels_2", "multiple_2",
             "megapixels_3", "multiple_3"],
        )
        self.assertEqual(THREE.RETURN_TYPES, ("INT",) * 6)
        self.assertEqual(
            THREE.RETURN_NAMES,
            ("width_1", "height_1", "width_2", "height_2", "width_3", "height_3"),
        )

    def test_combo_options_match_preset_lists(self):
        for cls in (RS, TWO, THREE):
            asp_widget = cls.INPUT_TYPES()["required"]["asp"]
            self.assertEqual(list(asp_widget[0]), nodes.ASPECT_RATIOS)
            self.assertIn(asp_widget[1]["default"], nodes.ASPECT_RATIOS)


class TestPresetTable(unittest.TestCase):
    def test_presets_span_widest_to_tallest(self):
        # Note: the definition list is only roughly ordered (5:4 precedes 4:3,
        # 1:2 precedes 9:16), so only the widest endpoint and the square are
        # guaranteed.
        ratios = [w / h for _, w, h in nodes._ASPECT_RATIO_DEFS]
        self.assertEqual(max(ratios), ratios[0])   # widest landscape first
        self.assertIn(1.0, ratios)                 # square preset present

    def test_map_covers_all_labels(self):
        self.assertEqual(set(nodes.ASPECT_RATIO_MAP), set(nodes.ASPECT_RATIOS))
        self.assertEqual(len(nodes.ASPECT_RATIOS), 15)


if __name__ == "__main__":
    unittest.main(verbosity=2)