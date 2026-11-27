"""Quarter-turns preserve build geometry, directional states, and clone contents."""
from contextlib import redirect_stdout
from io import StringIO
import itertools
from pathlib import Path
import sys
import unittest

import nbtlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from tools.build_settings import BuildProfile, Origin, load_build
from tools.orientation import OrientedBuilder, placement_bounds, rotate_command
from tools.project_settings import Placement
from tools.rcon_helper import MinecraftBuilder


class World:

  def __init__(self):
    self.blocks = {}
    self.commands = []
    self.mc = MinecraftBuilder.__new__(MinecraftBuilder)
    self.mc.cmd = self.apply

  def apply(self, command):
    self.commands.append(command)
    if command.startswith('forceload '):
      return
    if command.startswith('setblock '):
      _, x, y, z, block = command.split(' ', 4)
      self.blocks[int(x), int(y), int(z)] = block
      return
    if command.startswith('clone '):
      args = list(map(int, command.split()[1:10]))
      x1, y1, z1, x2, y2, z2, tx, ty, tz = args
      copied = {(tx + x - x1, ty + y - y1, tz + z - z1): self.blocks[x, y, z]
                for x, y, z in itertools.product(range(x1, x2 + 1), range(y1, y2 + 1), range(z1, z2 + 1))}
      self.blocks.update(copied)
      return
    args = command.split(' ', 7)
    low, high = list(map(int, args[1:4])), list(map(int, args[4:7]))
    for point in itertools.product(*(range(min(a, b), max(a, b) + 1) for a, b in zip(low, high))):
      self.blocks[point] = args[7]


def expected_point(point, origin, alpha):
  x, y, z = point
  dx, dz = x - origin.x, z - origin.z
  if alpha == 90:
    return origin.x - dz, y, origin.z + dx
  if alpha == 180:
    return origin.x - dx, y, origin.z - dz
  if alpha == 270:
    return origin.x + dz, y, origin.z - dx
  return point


def state_parts(block):
  name, _, properties = block.partition('[')
  return name, dict(item.split('=', 1) for item in properties.rstrip(']').split(',') if item)


def expected_state(block, alpha):
  name, properties = state_parts(block)
  compass = ['north', 'east', 'south', 'west']
  rotated = {}
  for key, value in properties.items():
    if key == 'facing' and value in compass:
      value = compass[(compass.index(value) + alpha // 90) % 4]
    if key == 'axis' and value in ('x', 'z') and alpha in (90, 270):
      value = 'z' if value == 'x' else 'x'
    if key in compass:
      key = compass[(compass.index(key) + alpha // 90) % 4]
    rotated[key] = value
  return name, rotated


class OrientationTests(unittest.TestCase):

  def test_house_states_and_geometry_at_each_orientation(self):
    profile = BuildProfile('Cottage', 'small house', Origin(123, 64, -44))
    design = load_build(profile.build)
    original = World()
    with redirect_stdout(StringIO()):
      design.build(original.mc, profile)
    for alpha in (0, 90, 180, 270):
      with self.subTest(alpha=alpha):
        rotated = World()
        with redirect_stdout(StringIO()):
          design.build(OrientedBuilder(rotated.mc, profile.origin, alpha, design.bounds(profile)), profile)
        shift = {0: (0, 0), 90: (10, 0), 180: (8, 10), 270: (0, 8)}[alpha]
        expected = {tuple(value + delta for value, delta in zip(expected_point(point, profile.origin, alpha),
                                                               (shift[0], 0, shift[1]))): expected_state(block, alpha)
                    for point, block in original.blocks.items()}
        actual = {point: state_parts(block) for point, block in rotated.blocks.items()}
        self.assertEqual(actual, expected)
        low, high = placement_bounds(profile, alpha)
        self.assertEqual(low, design.bounds(profile)[0])
        self.assertEqual(low, tuple(min(point[i] for point in actual) for i in range(3)))
        self.assertEqual(high, tuple(max(point[i] for point in actual) for i in range(3)))

  def test_half_turn_keeps_house_plot_and_columns_aligned(self):
    for x in (0, 22):
      profile = BuildProfile('Cottage', 'small house', Origin(x, 76, -25))
      self.assertEqual(placement_bounds(profile, 180), placement_bounds(profile, 0))
      self.assertEqual(placement_bounds(profile, 180), ((x - 4, 74, -29), (x + 12, 88, -11)))

  def test_cloned_tower_staircases_rotate_without_moving_extra_blocks(self):
    design = load_build('obsidian-citadel')
    origin = Origin(-401, 80, 152)
    geometry = design.CastleGeometry(origin.x, origin.y, origin.z, 80, 80, 16, 80)
    original = World()
    with redirect_stdout(StringIO()):
      design.CornerTowers(original.mc, geometry).build()
    bounds = tuple(tuple(select(point[i] for point in original.blocks) for i in range(3))
                   for select in (min, max))
    for alpha in (90, 180, 270):
      with self.subTest(alpha=alpha):
        rotated = World()
        with redirect_stdout(StringIO()):
          design.CornerTowers(OrientedBuilder(rotated.mc, origin, alpha, bounds), geometry).build()
        turned = [expected_point(point, origin, alpha) for point in original.blocks]
        shift = tuple(bounds[0][i] - min(point[i] for point in turned) for i in range(3))
        expected = {tuple(value + shift[i] for i, value in enumerate(expected_point(point, origin, alpha))): expected_state(block, alpha)
                    for point, block in original.blocks.items()}
        self.assertEqual({point: state_parts(block) for point, block in rotated.blocks.items()}, expected)

  def test_command_block_commands_rotate_with_the_component(self):
    command = 'setblock 104 81 200 command_block{Command:"fill 101 80 201 103 82 204 air",CustomName:\'{"text":"Gate"}\'}'
    rotated = rotate_command(command, Origin(100, 80, 200), 90)
    self.assertTrue(rotated.startswith('setblock 100 81 204 command_block[facing=east]'))
    data = nbtlib.parse_nbt('{' + rotated.split('{', 1)[1])
    self.assertEqual(str(data['Command']), 'fill 96 80 201 99 82 203 air')
    self.assertEqual(str(data['CustomName']), '{"text":"Gate"}')

  def test_summon_position_yaw_motion_and_tags(self):
    command = 'summon minecraft:horse 101 81 202 {Tags:["original"],Rotation:[30f,10f],Motion:[1d,2d,3d]}'
    rotated = rotate_command(command, Origin(100, 80, 200), 90)
    parts = rotated.split(maxsplit=5)
    self.assertEqual(parts[2:5], ['98', '81', '201'])
    data = nbtlib.parse_nbt(parts[5])
    self.assertEqual(list(map(float, data['Rotation'])), [120, 10])
    self.assertEqual(list(map(float, data['Motion'])), [-3, 2, 1])
    self.assertEqual(list(map(str, data['Tags'])), ['original'])

  def test_implicit_portal_axis_rotates_with_the_frame(self):
    command = 'fill 1 80 2 4 84 2 nether_portal'
    rotated = rotate_command(command, Origin(0, 80, 0), 90)
    self.assertEqual(rotated, 'fill -2 80 1 -2 84 4 nether_portal[axis=z]')

  def test_grid_angles_normalize_without_restricting_full_turns(self):
    for supplied, expected in ((-90, 270), (360, 0), (450, 90), (90.0, 90)):
      placement = Placement('House', 'Style', alpha=supplied).validate()
      self.assertEqual(placement.alpha, expected)
    with self.assertRaisesRegex(ValueError, 'multiple of 90'):
      Placement('House', 'Style', alpha=45).validate()


if __name__ == '__main__':
  unittest.main()
