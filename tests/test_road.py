"""Road footprints and headroom agree with oriented snapshot bounds."""
from contextlib import redirect_stdout
from io import StringIO
import itertools
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tools.build_settings import BuildProfile, Origin, load_build
from tools.orientation import OrientedBuilder, placement_bounds
from test_small_house import RecordedWorld


class RoadTests(unittest.TestCase):

  def test_configured_road_surface_and_clearance_at_every_orientation(self):
    design = load_build("road")
    for width, length in ((1, 1), (3, 12), (8, 5)):
      profile = BuildProfile("Village road", "road", Origin(-40, 70, 21), {"width": width, "length": length})
      profile.validate()
      for alpha in (0, 90, 180, 270):
        with self.subTest(width=width, length=length, alpha=alpha):
          world = RecordedWorld()
          bounds = design.bounds(profile)
          with redirect_stdout(StringIO()):
            design.build(OrientedBuilder(world.mc, profile.origin, alpha, bounds), profile)
          x_size, z_size = (length, width) if alpha in (90, 270) else (width, length)
          expected = {(x, y, z): "polished_andesite" if y == 69 else "air"
                      for x, y, z in itertools.product(range(-40, -40 + x_size), range(69, 72), range(21, 21 + z_size))}
          self.assertEqual(world.blocks, expected)
          self.assertEqual(placement_bounds(profile, alpha), ((-40, 69, 21), (-41 + x_size, 71, 20 + z_size)))
          self.assertEqual(world.load_changes, ["add", "remove"])

  def test_invalid_dimensions(self):
    for settings in ({"width": 0}, {"length": -1}, {"width": 1.5}, {"length": True}, {"radius": 5}):
      with self.subTest(settings=settings), self.assertRaises(ValueError):
        BuildProfile("Road", "road", settings=settings).validate()


if __name__ == "__main__":
  unittest.main()
