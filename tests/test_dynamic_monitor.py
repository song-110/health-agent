import unittest

from config.settings import FeatureConfig
from ingest.csv_source import CSVHealthSource
from medical.dynamic_monitor import evaluate_dynamic
from medical.dynamic_report import generate_reports


class TestDynamicMonitor(unittest.TestCase):
    def test_dynamic_alerts(self):
        source = CSVHealthSource("tests/fixtures/dynamic_7.csv", FeatureConfig())
        frame = source.load_daily_features()
        alerts = evaluate_dynamic(frame, FeatureConfig())
        indicators = {alert.indicator for alert in alerts}
        self.assertIn("rest_hr_7d_mean", indicators)
        self.assertIn("spo2_p50_3d_mean", indicators)
        self.assertIn("rdi_7d_mean", indicators)
        reports = generate_reports(alerts)
        self.assertTrue(reports)
        self.assertIn("2026-07-16", reports[-1].risk_analysis)


if __name__ == "__main__":
    unittest.main()
