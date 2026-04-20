import unittest

from python.thumbnail_classifier import StoolRecognition, ThumbnailFeatures, classify_features


class ThumbnailClassifierTests(unittest.TestCase):
    def test_rejects_low_sharpness(self):
        result = classify_features(
            ThumbnailFeatures(
                area=200,
                elongation=200,
                width_ratio=220,
                solidity=500,
                fragment_count=1,
                liquid_fraction=200,
                roughness=180,
                sharpness=20,
            )
        )
        self.assertFalse(result.valid)
        self.assertEqual(result.bristol_class, 0)
        self.assertEqual(result.recognition, StoolRecognition.UNKNOWN.value)

    def test_detects_type_7_watery_case(self):
        result = classify_features(
            ThumbnailFeatures(
                area=280,
                elongation=140,
                width_ratio=300,
                solidity=500,
                fragment_count=2,
                liquid_fraction=760,
                roughness=140,
                sharpness=180,
            )
        )
        self.assertTrue(result.valid)
        self.assertEqual(result.bristol_class, 7)
        self.assertEqual(result.recognition, StoolRecognition.WATERY.value)
        self.assertGreaterEqual(result.confidence, 75)

    def test_detects_type_4_dense_smooth_case(self):
        result = classify_features(
            ThumbnailFeatures(
                area=340,
                elongation=190,
                width_ratio=320,
                solidity=760,
                fragment_count=1,
                liquid_fraction=120,
                roughness=100,
                sharpness=210,
            )
        )
        self.assertTrue(result.valid)
        self.assertEqual(result.bristol_class, 4)
        self.assertEqual(result.recognition, StoolRecognition.FORMED.value)

    def test_detects_type_1_fragmented_hard_case(self):
        result = classify_features(
            ThumbnailFeatures(
                area=180,
                elongation=130,
                width_ratio=160,
                solidity=300,
                fragment_count=5,
                liquid_fraction=90,
                roughness=190,
                sharpness=170,
            )
        )
        self.assertTrue(result.valid)
        self.assertEqual(result.bristol_class, 1)
        self.assertEqual(result.recognition, StoolRecognition.HARD_FRAGMENTED.value)


if __name__ == "__main__":
    unittest.main()
