"""Space Explainer shows space at its real size and speed, so a picture must
agree with the dates and times its script quotes. The dates are EarthSky's
and The Old Farmer's Almanac's for Mars in 2027, as read on 29 Dec 2026."""
import unittest
from datetime import date

from tiktok import scenes_sky


def day(d):
    return (d - scenes_sky.J2000).days


class MarsTurns(unittest.TestCase):
    def test_mars_drifts_backwards_between_the_quoted_dates(self):
        # "from January 10, 2027, through April 1, 2027": two days either side
        # allow for the hour and for the mean orbits the scene uses.
        for d, back in ((date(2027, 1, 8), False), (date(2027, 1, 12), True),
                        (date(2027, 3, 30), True), (date(2027, 4, 3), False)):
            self.assertEqual(scenes_sky.moving_back(day(d)), back, d)


class DropRace(unittest.TestCase):
    def test_a_20_metre_drop_takes_its_real_time(self):
        # By hand, the square root of 2 x 20 / g with NASA's gravities.
        for g, seconds in ((1.62, 4.97), (3.71, 3.28), (9.8, 2.02), (23.1, 1.32)):
            self.assertAlmostEqual(scenes_sky.fall_seconds(20, g), seconds, delta=0.01)


if __name__ == "__main__":
    unittest.main()
