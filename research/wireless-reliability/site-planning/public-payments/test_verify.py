import shutil
import tempfile
import unittest
from pathlib import Path

from verify import HERE, verify


class PaymentAuditTests(unittest.TestCase):
    def test_public_extract(self):
        report = verify(HERE / "input")
        self.assertEqual(report["cumulative_net_payments_usd"], "298112.43")
        self.assertEqual(report["cumulative_carrier_reported_deployed_locations"], 227)
        self.assertEqual(report["net_paid_usd_per_reported_location"], "1313.27")
        self.assertEqual(
            report["jan_oct_2026_net_payments_usd_without_paired_deployment"], "40952.82"
        )

    def test_missing_month(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            shutil.copytree(HERE / "input", path, dirs_exist_ok=True)
            monthly = path / "monthly.csv"
            lines = monthly.read_text().splitlines(keepends=True)
            monthly.write_text("".join(lines[:1] + lines[2:]))
            with self.assertRaisesRegex(ValueError, "Payment months"):
                verify(path)

    def test_disagreeing_deployment(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            shutil.copytree(HERE / "input", path, dirs_exist_ok=True)
            tiers = path / "deployment.csv"
            tiers.write_text(tiers.read_text().replace('"227"', '"226"'))
            with self.assertRaisesRegex(ValueError, "Deployment counts"):
                verify(path)
