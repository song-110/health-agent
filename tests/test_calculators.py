import unittest

from config.settings import FeatureConfig
from features.calculators import build_daily_features


class TestCalculators(unittest.TestCase):
    def test_build_daily_features(self):
        frame = build_daily_features(
            hr={"2026-01-01": [70.0, 80.0, 90.0, 100.0, 110.0]},
            rest={"2026-01-01": [65.0]},
            spo2={"2026-01-01": [95.0, 96.0, 97.0]},
            sleep={},
            sport={"2026-01-01": [{"steps": 100, "distance": 80.0, "calorie": 200}]},
            stress={},
            active_hours={},
            alerts={"2026-01-01": {"high": 1, "low": 0}},
            config=FeatureConfig(),
        )
        self.assertEqual(len(frame.features), 1)
        feature = frame.features[0]
        self.assertEqual(feature.heart_rate.p90, 106.0)
        self.assertEqual(feature.sport.steps, 100)
        self.assertEqual(feature.alerts.high, 1)


if __name__ == "__main__":
    unittest.main()
