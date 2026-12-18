"""Exercise Windows context labels and bounds without a desktop or a Tk install."""
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "windows"))
if sys.platform == "win32":
    import agentrail
else:
    # Avoid importing Tk on machines without GUI support.
    with patch.dict(sys.modules, {"tkinter": MagicMock()}):
        import agentrail


class ContextMeterTests(unittest.TestCase):
    def test_missing_or_invalid_is_not_full_capacity(self):
        for item in (None, {}, "unknown", {"used": 10}, {"used": True, "limit": 10},
                     {"used": -1, "limit": 10}, {"used": 10, "limit": 0}):
            with self.subTest(item=item):
                self.assertIsNone(agentrail.context_meter(item))

    def test_values_are_per_thread(self):
        main = agentrail.context_meter({"used": 81234, "limit": 258400})
        child = agentrail.context_meter({"used": 1500, "limit": 2000})
        self.assertEqual(main.usage, "81.2K / 258.4K")
        self.assertEqual(main.remaining, 177166)
        self.assertEqual(main.percent_left, "69%")
        self.assertEqual(child.remaining, 500)
        self.assertEqual(child.filled, .75)
        self.assertEqual(child.percent_left, "25%")
        self.assertNotEqual(main.color, child.color)
        critical = agentrail.context_meter({"used": 90, "limit": 100})
        self.assertNotIn(critical.color, [child.color, main.color])

    def test_boundary_labels_and_overflow(self):
        for used, label in [(0, "100%"), (99, ">99%"), (100, "99%"),
                            (9900, "1%"), (9901, "<1%"),
                            (10000, "0%"), (10001, "0%")]:
            with self.subTest(used=used):
                item = agentrail.context_meter({"used": used, "limit": 10000})
                self.assertEqual(item.percent_left, label)
                self.assertEqual(item.filled, min(used/10000, 1))
                self.assertEqual(item.remaining, max(0, 10000-used))

    def test_short_screen(self):
        box = (0, 0, 600, 500)
        w, h, x, y = agentrail.position(box, box, 1.25, False, 810)
        self.assertLessEqual(x + w, box[2])
        self.assertLessEqual(y + h, box[3])
