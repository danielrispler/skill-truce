import unittest

import chart


class ChartTest(unittest.TestCase):
    def test_reads_skillclash_compliance(self):
        values = chart.read_compliance(chart.RESULTS.read_text(encoding="utf-8"))
        self.assertEqual(values, {"pair": 77.7, "bridge": 85.8, "SKILLCLASH merged": 87.5})

    def test_committed_svgs_are_current(self):
        self.assertEqual(chart.main(["--check"]), 0)


if __name__ == "__main__":
    unittest.main()
