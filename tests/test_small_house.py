"""Exercise the cottage's doors, roof, landscaping, and declared footprint."""
from contextlib import redirect_stdout
from io import StringIO
import itertools
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tools.build_settings import BuildProfile, Origin, load_build
from tools.rcon_helper import MinecraftBuilder


class RecordedWorld:

  def __init__(self):
    self.commands = []
    self.blocks = {}
    self.load_changes = []
    self.mc = MinecraftBuilder.__new__(MinecraftBuilder)
    self.mc.cmd = self.apply

  def apply(self, command):
    self.commands.append(command)
    if command.startswith("forceload "):
      self.load_changes.append(command.split()[1])
      return
    if command.startswith("setblock "):
      _, x, y, z, block = command.split(" ", 4)
      points = [(int(x), int(y), int(z))]
    else:
      _, x1, y1, z1, x2, y2, z2, block = command.split(" ", 7)
      pairs = zip(map(int, (x1, y1, z1)), map(int, (x2, y2, z2)))
      points = itertools.product(*(range(min(a, b), max(a, b) + 1) for a, b in pairs))
    for point in points:
      if block == "lantern[hanging=true]":
        x, y, z = point
        assert self.blocks.get((x, y + 1, z), "air") != "air", "Missing lantern support"
      self.blocks[point] = block


class SmallHouseTests(unittest.TestCase):

  def setUp(self):
    self.builder = load_build("small house")
    self.profile = BuildProfile("House showcase", "small house", Origin(200, 80, -100))
    self.world = RecordedWorld()
    with redirect_stdout(StringIO()):
      self.builder.build(self.world.mc, self.profile)

  def block(self, x, y, z):
    o = self.profile.origin
    return self.world.blocks.get((o.x + x, o.y + y, o.z + z), "air")

  def test_two_complete_supported_doors_and_clear_entrances(self):
    for z, facing in ((0, "north"), (10, "south")):
      for y, half in ((1, "lower"), (2, "upper")):
        block = self.block(4, y, z)
        self.assertTrue(block.startswith("dark_oak_door["))
        self.assertIn(f"half={half}", block)
        self.assertIn(f"facing={facing}", block)
        self.assertIn("open=false", block)
      self.assertEqual(self.block(4, 0, z), "spruce_planks")
      for y in (1, 2):
        self.assertEqual(self.block(4, y, z - 1), "air")
        self.assertEqual(self.block(4, y, z + 1), "air")

  def test_pitched_roof_and_smoking_chimney(self):
    for rise in range(5):
      self.assertIn("spruce_stairs[facing=east", self.block(-1 + rise, 5 + rise, 5))
      self.assertIn("spruce_stairs[facing=west", self.block(9 - rise, 5 + rise, 5))
    self.assertEqual(self.block(4, 10, 5), "spruce_slab[type=bottom]")
    self.assertIn("campfire[", self.block(6, 11, 8))
    self.assertIn("lit=true", self.block(6, 11, 8))
    self.assertTrue(self.block(6, 12, 8).startswith("iron_trapdoor["))

  def test_windows_lawn_hedges_flowers_and_furnishings(self):
    for x, z in ((1, 0), (6, 0), (1, 10), (6, 10), (0, 5), (8, 5)):
      self.assertTrue(self.block(x, 2, z).startswith("glass_pane["))
    self.assertEqual(self.block(-2, -1, 5), "grass_block")
    self.assertEqual(self.block(-3, 0, 5), "azalea_leaves[persistent=true]")
    self.assertEqual(self.block(1, 0, -2), "cornflower")
    self.assertEqual(self.block(4, -1, -4), "polished_andesite")
    self.assertIn("part=head", self.block(2, 1, 6))
    self.assertEqual(self.block(7, 1, 2), "crafting_table")

  def test_all_changes_fit_the_declared_bounds(self):
    for margin in (3, 4, 7):
      with self.subTest(margin=margin):
        profile = BuildProfile("House showcase", "small house", Origin(-21, 65, 17), {"yard_margin": margin})
        profile.validate()
        world = RecordedWorld()
        with redirect_stdout(StringIO()):
          self.builder.build(world.mc, profile)
        low, high = self.builder.bounds(profile)
        self.assertTrue(all(all(low[i] <= point[i] <= high[i] for i in range(3)) for point in world.blocks))
        self.assertEqual(tuple(min(point[i] for point in world.blocks) for i in range(3)), low)
        self.assertEqual(tuple(max(point[i] for point in world.blocks) for i in range(3)), high)
        self.assertEqual(world.load_changes, ["add", "remove"])
        self.assertLess(len(world.commands), 250)


if __name__ == "__main__":
  unittest.main()
