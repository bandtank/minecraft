"""Check optimized commands against the original design's final block layouts."""
from contextlib import redirect_stdout
import hashlib
from io import StringIO
import itertools
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tools.build_settings import load_build
from tools.rcon_helper import MinecraftBuilder

# Snapshots from the original command stream, before optimization.
EXPECTED_LAYOUTS = {
  "80,80,16,80": {
    "FoundationAndMoat": "66f8e7ac51ee7290530b7adaef76bd31baf56431b9a88ec8d196483503a8be73",
    "CurtainWalls": "f14094f511b2bb4261b2745951c9949dc739a5c5265747588c2c839aea254070",
    "CornerTowers": "e1ada33d1539615d30013c4253d59a436f2cfbaf68561ca2466e10b1bef40c0f",
    "GatehouseAndBridge": "f3faeaa61b0fd6b3ae8aa6babe28312df89b4056dbea9cc8c8d63169fc48617a",
    "CentralKeep": "8e95021eaa130f39de5f94d1df6725e2867ff1eac9728606951609562d7b4f6a",
    "Courtyard": "be03f1e40f0213f6900dbd49bccb89133cd41c76119a86b9268370a856b5292a"
  },
  "96,112,20,105": {
    "FoundationAndMoat": "a5ef0b68fbaa275dc751bd39f870a8c10b0c43db9d5df7c5538bde6fbf4575c3",
    "CurtainWalls": "f86b33e947922832b0cf1b86ce9b2e77ff35e75223e9b9db2418bc61c3eab544",
    "CornerTowers": "9144b101558087d7e68f73a15b5f5c8c174f2c2a5022de64c86bfbe4e2efb37c",
    "GatehouseAndBridge": "f0e130236d44116756371b55bc3b956bf102e2b592fbd091f8872e627c5a30db",
    "CentralKeep": "495b2f206d95e11d65ec087eed451d940d6f639da962e4960b6aff3a16fe8cc1",
    "Courtyard": "f795346687bbf1ac96efaa9b6964534d5988a804abee4bf6b7fd49a50c9a4521"
  },
  "81,85,10,17": {
    "FoundationAndMoat": "d99ea538d2b79003e4550cb8e5cb8a09c30279b5fba808d96f243eeb2b35af78",
    "CurtainWalls": "81165a5ddde6943c0859e170bee1eb493393cd1d233e866cd04117c041f2bdeb",
    "CornerTowers": "cf2098d01b2d3c2e2ef67e8bd5f144aa563368edf0007be584d1a3ff585a1551",
    "GatehouseAndBridge": "d21a47cbbdd05ee5dfd6dc85d5cf5d39f47fa884f874a920da8cd957af1fa997",
    "CentralKeep": "36e247a054f58f693c1a7a5df8aeaf2182cebff56c26540eac5510f67aa9e5db",
    "Courtyard": "30cab2fa03c064f2179dc9613bd9f6d8e1f2eddfbb8ec550011a2a2de360ee70"
  }
}


def simulate(commands):
  blocks = {}
  entities = []
  for command in commands:
    kind = command.split(" ", 1)[0]
    if kind == "setblock":
      _, x, y, z, block = command.split(" ", 4)
      blocks[int(x), int(y), int(z)] = block
    elif kind == "fill":
      args = command.split(" ", 7)
      x1, y1, z1, x2, y2, z2 = map(int, args[1:7])
      ranges = [range(min(a, b), max(a, b) + 1) for a, b in ((x1, x2), (y1, y2), (z1, z2))]
      assert len(ranges[0]) * len(ranges[1]) * len(ranges[2]) <= 32768
      for position in itertools.product(*ranges):
        blocks[position] = args[7]
    elif kind == "clone":
      x1, y1, z1, x2, y2, z2, tx, ty, tz = map(int, command.split()[1:10])
      copied = {}
      for x, y, z in itertools.product(range(x1, x2 + 1), range(y1, y2 + 1), range(z1, z2 + 1)):
        # Every copied cell must have been initialized by the builder itself.
        copied[tx + x - x1, ty + y - y1, tz + z - z1] = blocks[x, y, z]
      assert len(copied) <= 32768
      assert not any(x1 <= x <= x2 and y1 <= y <= y2 and z1 <= z <= z2 for x, y, z in copied)
      blocks.update(copied)
    else:
      entities.append(command)
  snapshot = json.dumps([sorted(blocks.items()), entities])
  return hashlib.sha256(snapshot.encode()).hexdigest()


def record(section, geometry):
  commands = []
  mc = MinecraftBuilder.__new__(MinecraftBuilder)
  mc.cmd = commands.append
  with redirect_stdout(StringIO()):
    section(mc, geometry).build()
  return commands


class BuildEfficiencyTests(unittest.TestCase):

  def test_original_layout_is_preserved(self):
    builder = load_build("obsidian-citadel")
    for dimensions, sections in EXPECTED_LAYOUTS.items():
      geometry = builder.CastleGeometry(-401, 80, 152, *map(int, dimensions.split(",")))
      count = 0
      for section_name, expected in sections.items():
        with self.subTest(dimensions=dimensions, section=section_name):
          commands = record(getattr(builder, section_name), geometry)
          self.assertEqual(simulate(commands), expected)
          count += len(commands)
      if dimensions == "80,80,16,80":
        self.assertLessEqual(count, 1100)  # Original design used 2,539 commands.

  def test_fill_splitting_covers_each_block_once(self):
    cases = [(0, 0, 0, 49999, 0, 0), (0, 49999, 0, 0, 0, 0),
             (-250, 80, -250, 249, 80, 249), (-100, 90, 50, -1, 189, 149)]
    for coordinates in cases:
      with self.subTest(coordinates=coordinates):
        mc = MinecraftBuilder.__new__(MinecraftBuilder)
        commands = []
        mc.cmd = commands.append
        mc.safe_fill(*coordinates, "stone")
        boxes = [list(map(int, command.split()[1:7])) for command in commands]
        lower = [min(a, b) for a, b in zip(coordinates[:3], coordinates[3:])]
        upper = [max(a, b) for a, b in zip(coordinates[:3], coordinates[3:])]
        total = 0
        for box in boxes:
          sizes = [box[i + 3] - box[i] + 1 for i in range(3)]
          volume = sizes[0] * sizes[1] * sizes[2]
          self.assertLessEqual(volume, 32768)
          total += volume
          self.assertTrue(all(lower[i] <= box[i] <= box[i + 3] <= upper[i] for i in range(3)))
        expected = 1
        for a, b in zip(lower, upper):
          expected *= b - a + 1
        self.assertEqual(total, expected)
        for first, second in itertools.combinations(boxes, 2):
          overlap = all(max(first[i], second[i]) <= min(first[i + 3], second[i + 3]) for i in range(3))
          self.assertFalse(overlap)

  def test_nbt_quotes_survive_rcon_transport(self):
    mc = MinecraftBuilder.__new__(MinecraftBuilder)
    mc.client = Mock()
    mc.delay = 0
    command = 'setblock 1 80 2 command_block{Command:"fill 1 80 2 3 80 4 air"}'
    with patch("tools.rcon_helper.time.sleep"):
      mc.cmd(command)
    mc.client.run.assert_called_once_with(command)


if __name__ == "__main__":
  unittest.main()
