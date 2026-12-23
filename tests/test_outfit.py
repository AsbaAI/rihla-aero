"""Tests sur aplats synthétiques sans données de personne."""

import unittest

import numpy as np

from services.vision.outfit import consensus, signature

BOX = (120, 25, 80, 80)
RED, BLUE, GREEN = (0, 0, 235), (232, 0, 0), (0, 238, 0)


def scene(upper=RED, lower=BLUE):
    image = np.zeros((240, 320, 3), dtype=np.uint8)
    image[132:175, 90:230] = upper
    image[175:220, 90:230] = lower
    return image


class OutfitTests(unittest.TestCase):
    def test_color_order_and_lighting(self):
        for gain in (0.42, 0.74, 1):
            image = (scene() * gain).astype(np.uint8)
            self.assertEqual(signature(image, np.array(BOX)), ("red", "blue"))
        self.assertEqual(signature(scene(BLUE, GREEN), BOX), ("blue", "green"))
        self.assertEqual(signature(scene(GREEN, GREEN), BOX), ("green", "green"))
        self.assertEqual(
            signature(scene((26,) * 3, (221,) * 3), BOX), ("black", "white")
        )

    def test_face_changes_have_no_effect_and_input_is_untouched(self):
        image = scene()
        image[:132] = np.random.default_rng(19).integers(
            0, 256, image[:132].shape, dtype=np.uint8
        )
        original = image.copy()
        self.assertEqual(signature(image, BOX), ("red", "blue"))
        np.testing.assert_array_equal(original, image)

    def test_incomplete_view_or_invalid_box(self):
        image = scene()
        for box in (
            None,
            (),
            (120, 25, 80),
            (1, 25, 80, 80),
            (255, 25, 80, 80),
            (120, -10, 80, 80),
            (120, 25, 0, 80),
            (120, 25, 80, 15),
            (120, 25, 80.1, 80),
        ):
            self.assertIsNone(signature(image, box))
        for frame in (None, image[:, :, 0], image.astype(float), image[:193]):
            self.assertIsNone(signature(frame, BOX))

    def test_multi_color_and_uncertain_saturation(self):
        image = scene()
        image[130:175, 110:122] = GREEN
        self.assertEqual(signature(image, BOX), ("red", "blue"))
        image[130:175, 110:160] = GREEN
        self.assertIsNone(signature(image, BOX))
        self.assertIsNone(signature(scene(lower=(163, 163, 205)), BOX))

    def test_last_three_must_agree(self):
        pair = ("red", "blue")
        for stream in (
            [],
            [pair, pair],
            [pair, None, pair],
            [pair] * 3 + [None],
            [pair, pair, ("blue", "red")],
            [("other", "blue")] * 3,
            ["xy"] * 3,
        ):
            self.assertIsNone(consensus(stream))
        self.assertEqual(consensus(iter([None] + [pair] * 3)), pair)
