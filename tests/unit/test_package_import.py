import importlib
import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


class PackageImportTest(unittest.TestCase):
    def test_package_import(self):
        package = importlib.import_module("heatmap_nifty50")
        self.assertTrue(hasattr(package, "render_app"))
        self.assertTrue(hasattr(package, "UpstoxNiftyContributionEngine"))


if __name__ == "__main__":
    unittest.main()
