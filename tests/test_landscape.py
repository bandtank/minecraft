"""Targeted Anvil capture and a house-build/landscape-reset round trip."""
from contextlib import redirect_stdout
from copy import deepcopy
import gzip
from io import BytesIO, StringIO
import itertools
import json
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
import zlib

import nbtlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import build
import reset
from tools import landscape
from tools.build_settings import BuildProfile, Origin, load_build
from tools.plot_snapshot import block_index, capture, decode, read_snapshot, tag_summon, write_snapshot
from tools.region_reader import RegionReader, Section, block_state
from tools.rcon_helper import MinecraftBuilder
from tools.scan_world import world_identity
from tools.structure_templates import install_templates, palette_entry, remove_templates, template_directory, template_tiles


REMOTE_COMMAND = landscape.remote_command

STATES = ["minecraft:air", "minecraft:chest[facing=west,type=single,waterlogged=false]",
          "minecraft:grass_block[snowy=false]", "minecraft:dirt", "minecraft:water[level=0]",
          "minecraft:oak_log[axis=x]", "minecraft:spruce_stairs[facing=east,half=top,shape=straight,waterlogged=false]"]
STATES += [f"minecraft:{name}" for name in ("stone", "granite", "diorite", "andesite", "sand", "gravel",
                                         "calcite", "clay", "deepslate", "tuff", "coal_ore", "iron_ore", "gold_ore")]


def patterned_state(x, y, z):
  return STATES[((y & 15) * 256 + (z & 15) * 16 + (x & 15)) % len(STATES)]


def lawn_state(x, y, z):
  if (x, y, z) == (-3, 0, 5):
    return STATES[1]
  if y == -2:
    return "minecraft:dirt"
  if y == -1:
    return "minecraft:grass_block[snowy=false]"
  if (x, y, z) == (-2, 0, 5):
    return "minecraft:cornflower"
  return "minecraft:air"


def make_section(cx, cz, sy, state_at):
  palette, lookup, indices = [], {}, []
  for y, z, x in itertools.product(range(16), repeat=3):
    state = state_at(cx * 16 + x, sy * 16 + y, cz * 16 + z)
    if state not in lookup:
      lookup[state] = len(palette)
      palette.append(palette_entry(state))
    indices.append(lookup[state])
  states = nbtlib.Compound({"palette": nbtlib.List[nbtlib.Compound](palette)})
  if len(palette) > 1:
    bits = max(4, (len(palette) - 1).bit_length())
    per_long = 64 // bits
    packed = [0] * ((4096 + per_long - 1) // per_long)
    for index, value in enumerate(indices):
      packed[index // per_long] |= value << ((index % per_long) * bits)
    signed = [value if value < 1 << 63 else value - (1 << 64) for value in packed]
    states["data"] = nbtlib.LongArray(signed)
  return nbtlib.Compound({"Y": nbtlib.Byte(sy), "block_states": states})


def write_regions(directory, chunks, compression=2, external=False):
  grouped = {}
  for point, chunk in chunks.items():
    grouped.setdefault((point[0] // 32, point[1] // 32), {})[point] = chunk
  directory.mkdir(parents=True, exist_ok=True)
  for (rx, rz), records in grouped.items():
    header = bytearray(8192)
    body = bytearray()
    for (cx, cz), chunk in records.items():
      stream = BytesIO()
      chunk.write(stream)
      raw = stream.getvalue()
      payload = gzip.compress(raw) if compression == 1 else zlib.compress(raw) if compression == 2 else raw
      codec = compression | (128 if external else 0)
      if external:
        (directory / f"c.{cx}.{cz}.mcc").write_bytes(payload)
        payload = b""
      record = struct.pack(">IB", len(payload) + 1, codec) + payload
      sectors = (len(record) + 4095) // 4096
      slot = 4 * ((cx % 32) + 32 * (cz % 32))
      header[slot:slot + 4] = (2 + len(body) // 4096).to_bytes(3, "big") + bytes([sectors])
      body.extend(record.ljust(sectors * 4096, b"\0"))
    (directory / f"r.{rx}.{rz}.mca").write_bytes(header + body)


def make_world(directory, bounds, state_at=lawn_state, entities=(), modern=False):
  low, high = bounds
  chunks = {}
  for cx in range(low[0] // 16, high[0] // 16 + 1):
    for cz in range(low[2] // 16, high[2] // 16 + 1):
      sections = [make_section(cx, cz, sy, state_at) for sy in range(low[1] // 16, high[1] // 16 + 1)]
      block_entities = [entity for entity in entities if int(entity['x']) // 16 == cx and int(entity['z']) // 16 == cz]
      chunks[cx, cz] = nbtlib.File({
        "xPos": nbtlib.Int(cx), "zPos": nbtlib.Int(cz), "DataVersion": nbtlib.Int(4325),
        "Status": nbtlib.String("minecraft:full"),
        "sections": nbtlib.List[nbtlib.Compound](sections),
        "block_entities": nbtlib.List[nbtlib.Compound](block_entities),
      })
  region = directory / "dimensions/minecraft/overworld/region" if modern else directory / "region"
  write_regions(region, chunks)
  nbtlib.File({"Data": nbtlib.Compound({"WorldGenSettings": nbtlib.Compound({"seed": nbtlib.Long(42)})})}).save(directory / 'level.dat', gzipped=True)
  return chunks


def original_chest():
  return nbtlib.Compound({
    "id": nbtlib.String("minecraft:chest"),
    "x": nbtlib.Int(-3), "y": nbtlib.Int(0), "z": nbtlib.Int(5),
    "Items": nbtlib.List[nbtlib.Compound]([nbtlib.Compound({
      "Slot": nbtlib.Byte(0), "id": nbtlib.String("minecraft:diamond"), "count": nbtlib.Int(3),
    })]),
    "CustomName": nbtlib.String('A long original name ' + 'x' * 5000),
    "LootTableSeed": nbtlib.Long(123456789012345),
  })


def snapshot_blocks(snapshot):
  low, high = snapshot['bounds']
  data = decode(snapshot)
  return {point: snapshot['palette'][data[block_index(point, snapshot['bounds'])]]
          for point in itertools.product(*(range(a, b + 1) for a, b in zip(low, high)))}


class MemoryRCON(MinecraftBuilder):

  def __init__(self, snapshot, directory):
    self.blocks = snapshot_blocks(snapshot)
    self.entities = {tuple(entity['position']): nbtlib.parse_nbt(entity['nbt']) for entity in snapshot['block_entities']}
    self.directory = directory
    self.commands = []
    self.saving = True
    self.frozen = False
    self.fail_place = False
    self.seed = 42

  def cmd(self, command):
    self.commands.append(command)
    if command == 'seed':
      return f'Seed: [{self.seed}]'
    if command.startswith('forceload '):
      return 'Chunks marked'
    if ' if loaded ' in command:
      return 'Test passed'
    if command == 'save-off':
      previous = self.saving
      self.saving = False
      return 'Automatic saving is now disabled' if previous else 'Saving is already turned off'
    if command == 'save-on':
      self.saving = True
      return 'Automatic saving is now enabled'
    if command == 'save-all flush':
      return 'Saved the game'
    if command == 'tick query':
      return 'The game is frozen' if self.frozen else 'The game is running normally at 20 ticks per second'
    if command.startswith('tick '):
      self.frozen = command == 'tick freeze'
      return 'The game is frozen' if self.frozen else 'The game is running normally'
    if ' run kill ' in command:
      return 'No entity was found'
    if command.startswith('place template '):
      return self.place(command)
    if command.startswith('setblock '):
      _, x, y, z, block = command.split(' ', 4)
      self.blocks[int(x), int(y), int(z)] = block
      return 'Changed the block'
    _, x1, y1, z1, x2, y2, z2, block = command.split(' ', 7)
    block = block.removesuffix(' strict')
    low, high = list(map(int, (x1, y1, z1))), list(map(int, (x2, y2, z2)))
    for point in itertools.product(*(range(min(a, b), max(a, b) + 1) for a, b in zip(low, high))):
      self.blocks[point] = block
      self.entities.pop(point, None)
    return 'Successfully filled blocks'

  def place(self, command):
    if self.fail_place:
      return 'Unknown or incomplete command'
    arguments = command.split()
    resource = arguments[2].split(':', 1)[1]
    identifier, name = resource.split('/')
    origin = tuple(map(int, arguments[3:6]))
    template = nbtlib.load(template_directory(self.directory, identifier) / f'{name}.nbt')
    self.assert_strict = arguments[-1] == 'strict'
    for entry in template['blocks']:
      position = tuple(origin[i] + int(entry['pos'][i]) for i in range(3))
      self.blocks[position] = block_state(template['palette'][int(entry['state'])])
      if 'nbt' in entry:
        entity = deepcopy(entry['nbt'])
        entity.update({key: nbtlib.Int(value) for key, value in zip(('x', 'y', 'z'), position)})
        self.entities[position] = entity
    return f'Loaded template "{arguments[2]}" at {origin[0]}, {origin[1]}, {origin[2]}'


class RemoteFixture:

  def __init__(self, directory, snapshot):
    self.directory = directory
    self.snapshot = snapshot
    self.calls = []
    self.fail_scan = False

  def run(self, settings, arguments, payload=None):
    self.calls.append(arguments)
    if arguments[0] == '--describe':
      return json.dumps(world_identity(self.directory)).encode()
    if arguments[0] == '--scan':
      if self.fail_scan:
        raise OSError('SSH disconnected')
      return gzip.compress(json.dumps(self.snapshot).encode())
    if arguments[0] == '--install':
      return json.dumps(install_templates(json.loads(gzip.decompress(payload)), self.directory)).encode()
    remove_templates(self.directory, arguments[1])
    return b''


class LandscapeTests(unittest.TestCase):

  def setUp(self):
    self.temporary = TemporaryDirectory()
    self.addCleanup(self.temporary.cleanup)
    self.root = Path(self.temporary.name)
    self.directory = self.root / 'world'
    self.profile = BuildProfile('small house', 'small house', Origin(0, 0, 0))
    self.bounds = load_build('small house').bounds(self.profile)
    self.chest = original_chest()
    self.chunks = make_world(self.directory, self.bounds, entities=[self.chest])
    self.snapshot = capture(self.directory, self.bounds)
    self.snapshot['world_identity'] = world_identity(self.directory)
    self.mc = MemoryRCON(self.snapshot, self.directory)
    self.remote = RemoteFixture(self.directory, self.snapshot)
    settings = landscape.SSHSettings('fixture-host', '/fixture/Minecraft')
    self.patches = [patch.object(landscape, 'SNAPSHOT_DIR', self.root / 'local-snapshots'),
                    patch.object(landscape, 'ssh_settings', return_value=settings),
                    patch.object(landscape, 'remote_command', side_effect=self.remote.run)]
    for item in self.patches:
      item.start()
      self.addCleanup(item.stop)

  def capture_original(self):
    with redirect_stdout(StringIO()):
      return landscape.ensure_original(self.mc, self.profile, self.bounds)

  def test_string_block_palettes(self):
    uniform = Section(nbtlib.Compound({'block_states': nbtlib.Compound({
      'palette': nbtlib.List[nbtlib.String](['minecraft:air']),
    })}))
    self.assertEqual(uniform.state(15, -1, 15), 'minecraft:air')
    self.assertEqual(uniform.palette_format, 'id')
    packed = Section(nbtlib.Compound({'block_states': nbtlib.Compound({
      'palette': nbtlib.List[nbtlib.String](['minecraft:stone', 'minecraft:air']),
      'data': nbtlib.LongArray([0x1010101010101010] * 256),
    })}))
    self.assertEqual(packed.state(0, 0, 0), 'minecraft:stone')
    self.assertEqual(packed.state(1, 0, 0), 'minecraft:air')

  def test_new_compound_and_wrapped_string_block_states(self):
    entries = [nbtlib.Compound({'id': nbtlib.String('minecraft:grass_block'),
                              'properties': nbtlib.Compound({'snowy': nbtlib.String('false')})}),
               nbtlib.Compound({'': nbtlib.String('minecraft:air')})]
    section = Section(nbtlib.Compound({'block_states': nbtlib.Compound({
      'palette': nbtlib.List[nbtlib.Compound](entries),
      'data': nbtlib.LongArray([0x1010101010101010] * 256),
    })}))
    self.assertEqual(section.state(0, 0, 0), 'minecraft:grass_block[snowy=false]')
    self.assertEqual(section.state(1, 0, 0), 'minecraft:air')
    self.assertEqual(section.palette_format, 'id')
    with self.assertRaises(ValueError):
      block_state(nbtlib.Compound())

  def test_new_palette_capture_house_build_and_reset(self):
    for chunk in self.chunks.values():
      chunk['DataVersion'] = nbtlib.Int(5023)
      for section in chunk['sections']:
        entries = []
        for old in section['block_states']['palette']:
          if 'Properties' in old:
            entries.append(nbtlib.Compound({'id': old['Name'], 'properties': old['Properties']}))
          else:
            entries.append(nbtlib.Compound({'': old['Name']}))
        section['block_states']['palette'] = nbtlib.List[nbtlib.Compound](entries)
      # Uniform air sections above the plot still appear in real saved chunks.
      chunk['sections'].append(nbtlib.Compound({'Y': nbtlib.Byte(1), 'block_states': nbtlib.Compound({
        'palette': nbtlib.List[nbtlib.String](['minecraft:air']),
      })}))
    write_regions(self.directory / 'dimensions/minecraft/overworld/region', self.chunks)
    snapshot = capture(self.directory, self.bounds)
    snapshot['world_identity'] = world_identity(self.directory)
    self.assertEqual(snapshot['palette_format'], 'id')
    self.assertEqual(snapshot_blocks(snapshot), snapshot_blocks(self.snapshot))
    _, _, template = next(template_tiles(snapshot))
    self.assertTrue(all('id' in entry and 'Name' not in entry for entry in template['palette']))
    self.assertTrue(any('properties' in entry for entry in template['palette']))
    self.remote.snapshot = snapshot
    self.mc = MemoryRCON(snapshot, self.directory)
    baseline = self.capture_original()
    with redirect_stdout(StringIO()):
      load_build('small house').build(self.mc, self.profile)
      landscape.restore_original(self.mc, baseline)
    self.assertEqual(self.mc.blocks, snapshot_blocks(snapshot))
    self.assertEqual(self.mc.entities[-3, 0, 5], self.chest)

  def test_negative_coordinates_and_padded_palette_data(self):
    bounds = ((-2, -2, -2), (2, 2, 2))
    directory = self.root / 'pattern-world'
    make_world(directory, bounds, patterned_state)
    snapshot = capture(directory, bounds)
    for point, state in snapshot_blocks(snapshot).items():
      self.assertEqual(state, patterned_state(*point))

  def test_chunk_compression_and_external_storage(self):
    for codec, external in itertools.product((1, 2, 3), (False, True)):
      with self.subTest(codec=codec, external=external):
        write_regions(self.directory / 'region', self.chunks, codec, external)
        self.assertEqual(snapshot_blocks(capture(self.directory, self.bounds)), snapshot_blocks(self.snapshot))

  def test_modern_world_layout_and_template_paths(self):
    directory = self.root / 'modern-world'
    make_world(directory, self.bounds, modern=True)
    snapshot = capture(directory, self.bounds)
    templates = install_templates(snapshot, directory)
    self.assertEqual(len(templates), 1)
    self.assertTrue((directory / 'generated/world_tools/structure' / snapshot['id']).is_dir())
    remove_templates(directory, snapshot['id'])
    self.assertFalse(template_directory(directory, snapshot['id']).exists())

  def test_original_is_local_and_not_overwritten_on_rebuild(self):
    first = self.capture_original()
    path = landscape.snapshot_path(self.profile.name)
    original = path.read_bytes()
    self.mc.commands.clear()
    second = self.capture_original()
    self.assertEqual(first['id'], second['id'])
    self.assertEqual(path.read_bytes(), original)
    self.assertEqual(self.mc.commands, ['seed'])
    self.assertTrue(self.mc.saving)
    self.assertEqual(sum(call[0] == '--scan' for call in self.remote.calls), 1)

  def test_failed_scan_resumes_saving_without_creating_snapshot(self):
    self.remote.fail_scan = True
    with self.assertRaises(OSError), redirect_stdout(StringIO()):
      landscape.ensure_original(self.mc, self.profile, self.bounds)
    self.assertTrue(self.mc.saving)
    self.assertFalse(landscape.snapshot_path(self.profile.name).exists())
    self.assertTrue(self.mc.commands[-1].startswith('forceload remove'))

  def test_already_paused_saving_remains_paused(self):
    self.mc.saving = False
    self.capture_original()
    self.assertFalse(self.mc.saving)
    self.assertNotIn('save-on', self.mc.commands)

  def test_house_build_and_reset_restore_exact_blocks_and_inventory(self):
    snapshot = self.capture_original()
    original = dict(self.mc.blocks)
    outside = (-5, 0, 5)
    self.mc.blocks[outside] = 'minecraft:diamond_block'
    with redirect_stdout(StringIO()):
      load_build('small house').build(self.mc, self.profile)
      self.assertNotEqual({point: self.mc.blocks[point] for point in original}, original)
      landscape.restore_original(self.mc, snapshot)
    self.assertEqual({point: self.mc.blocks[point] for point in original}, original)
    self.assertEqual(self.mc.blocks[outside], 'minecraft:diamond_block')
    self.assertEqual(self.mc.entities[-3, 0, 5], self.chest)
    self.assertFalse(self.mc.frozen)
    self.assertTrue(self.mc.assert_strict)
    self.assertEqual(sum(command.startswith('place template ') for command in self.mc.commands), 1)
    self.assertFalse(template_directory(self.directory, snapshot['id']).exists())
    self.assertTrue(landscape.snapshot_path(self.profile.name).is_file())

  def test_restore_failure_unfreezes_and_keeps_local_original(self):
    snapshot = self.capture_original()
    self.mc.fail_place = True
    with self.assertRaises(ValueError), redirect_stdout(StringIO()):
      landscape.restore_original(self.mc, snapshot)
    self.assertFalse(self.mc.frozen)
    self.assertTrue(landscape.snapshot_path(self.profile.name).is_file())
    self.assertFalse(template_directory(self.directory, snapshot['id']).exists())

  def test_changed_plot_does_not_replace_original(self):
    self.capture_original()
    moved = BuildProfile('small house', 'small house', Origin(20, 0, 0))
    with self.assertRaisesRegex(ValueError, 'another plot'):
      landscape.ensure_original(self.mc, moved, load_build('small house').bounds(moved))

  def test_failed_refresh_keeps_previous_snapshot(self):
    self.capture_original()
    path = landscape.snapshot_path(self.profile.name)
    previous = path.read_bytes()
    self.remote.fail_scan = True
    with self.assertRaises(OSError), redirect_stdout(StringIO()):
      landscape.ensure_original(self.mc, self.profile, self.bounds, refresh=True)
    self.assertEqual(path.read_bytes(), previous)
    self.assertTrue(self.mc.saving)

  def test_failed_restore_prevents_standalone_refresh_scan(self):
    self.capture_original()
    self.remote.calls.clear()
    self.mc.fail_place = True
    with self.assertRaises(ValueError), redirect_stdout(StringIO()):
      landscape.ensure_original(self.mc, self.profile, self.bounds, refresh=True)
    self.assertFalse(any(call[0] == '--scan' for call in self.remote.calls))

  def test_multiple_templates_cover_only_snapshot_bounds(self):
    snapshot = deepcopy(self.snapshot)
    snapshot['bounds'] = [[0, 0, 0], [39, 1, 2]]
    snapshot['palette'] = ['minecraft:air', 'minecraft:stone']
    snapshot['runs'] = [[1, 100], [0, 140]]
    snapshot['block_entities'] = []
    restored = {}
    for _, origin, template in template_tiles(snapshot):
      for block in template['blocks']:
        point = tuple(origin[i] + int(block['pos'][i]) for i in range(3))
        self.assertNotIn(point, restored)
        restored[point] = str(template['palette'][int(block['state'])]['Name'])
    self.assertEqual(restored, snapshot_blocks(snapshot))

  def test_invalid_snapshot_is_rejected_before_reset(self):
    snapshot = deepcopy(self.snapshot)
    snapshot['runs'] = [[0, 1]]
    with self.assertRaises(ValueError):
      write_snapshot(self.root / 'invalid.json.gz', snapshot)
    self.assertEqual(self.mc.commands, [])

  def test_spawn_tag_preserves_existing_entity_nbt(self):
    command = 'summon minecraft:horse 1 80 2 {Tags:["existing"],Tame:1b}'
    tagged = tag_summon(command, 'world_build_fixture')
    nbt = nbtlib.parse_nbt(tagged.split(maxsplit=5)[5])
    self.assertEqual(list(map(str, nbt['Tags'])), ['existing', 'world_build_fixture'])
    self.assertEqual(nbt['Tame'], nbtlib.Byte(1))

  def test_failed_capture_prevents_build_and_closes_connection(self):
    with patch.object(build, 'load_connection') as connection, patch.object(build, 'load_build') as design, patch.object(build, 'ensure_original', side_effect=OSError('scan failed')), patch('tools.rcon_helper.MinecraftBuilder') as client:
      with self.assertRaises(OSError):
        build.run_build(self.profile)
      design.return_value.build.assert_not_called()
      client.return_value.close.assert_called_once()

  def test_signed_long_block_states(self):
    section = Section(nbtlib.Compound({"block_states": nbtlib.Compound({
      "palette": nbtlib.List[nbtlib.Compound]([palette_entry(state) for state in STATES[:16]]),
      "data": nbtlib.LongArray([-1] * 256),
    })}))
    self.assertEqual(section.state(0, 0, 0), STATES[15])
    self.assertEqual(section.state(15, 15, 15), STATES[15])

  def test_reset_preserves_an_existing_tick_freeze(self):
    snapshot = self.capture_original()
    self.mc.frozen = True
    with redirect_stdout(StringIO()):
      landscape.restore_original(self.mc, snapshot)
    self.assertTrue(self.mc.frozen)
    self.assertNotIn('tick unfreeze', self.mc.commands)

  def test_ssh_disables_extra_forwarding_and_quotes_paths(self):
    settings = landscape.SSHSettings('fixture-host', '/repo path/with spaces')
    response = Mock(returncode=0, stdout=b'fixture', stderr=b'')
    with patch('tools.landscape.subprocess.run', return_value=response) as process:
      self.assertEqual(REMOTE_COMMAND(settings, ['--describe']), b'fixture')
    arguments = process.call_args.args[0]
    self.assertIn('ClearAllForwardings=yes', arguments)
    self.assertIn("cd '/repo path/with spaces' &&", arguments[-1])
    with patch('tools.landscape.subprocess.run', side_effect=subprocess.TimeoutExpired('ssh', 300)):
      with self.assertRaisesRegex(OSError, 'Timed out'):
        REMOTE_COMMAND(settings, ['--describe'])

  def test_mismatched_rcon_world_is_rejected_before_changes(self):
    snapshot = self.capture_original()
    self.mc.commands.clear()
    self.mc.seed = 99
    with self.assertRaisesRegex(ValueError, 'different worlds'):
      landscape.restore_original(self.mc, snapshot)
    self.assertEqual(self.mc.commands, ['seed'])
    self.assertFalse(template_directory(self.directory, snapshot['id']).exists())

  def test_server_helper_binary_protocol(self):
    repo = Path(__file__).resolve().parents[1]
    command = [sys.executable, '-m', 'src.tools.scan_world', '--world', str(self.directory)]
    scanned = subprocess.run(
      [*command, '--scan', *map(str, self.bounds[0]), *map(str, self.bounds[1])],
      cwd=repo, capture_output=True, check=True,
    )
    snapshot = json.loads(gzip.decompress(scanned.stdout))
    self.assertEqual(snapshot_blocks(snapshot), snapshot_blocks(self.snapshot))
    self.assertEqual(snapshot['world_identity'], world_identity(self.directory))
    installed = subprocess.run(
      [*command, '--install'], input=scanned.stdout, cwd=repo, capture_output=True, check=True,
    )
    self.assertEqual(len(json.loads(installed.stdout)), 1)
    subprocess.run([*command, '--remove', snapshot['id']], cwd=repo, capture_output=True, check=True)
    self.assertFalse(template_directory(self.directory, snapshot['id']).exists())

  def test_reset_preview_needs_neither_ssh_nor_rcon(self):
    self.capture_original()
    with patch.object(reset, 'load_connection', side_effect=AssertionError('connected')), patch.object(landscape, 'remote_command', side_effect=AssertionError('SSH')), redirect_stdout(StringIO()) as output:
      reset.run_command(type('Args', (), {'profile': self.profile.name, 'preview': True})())
    self.assertIn('Restore bounds', output.getvalue())


if __name__ == '__main__':
  unittest.main()
