"""Relative projects, oriented components, and project-scoped landscape reset."""
from contextlib import redirect_stdout
from copy import deepcopy
from dataclasses import asdict
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

import build
import projects
import profiles
import reset
from tools import build_settings, landscape, project_settings
from tools.build_settings import BuildProfile, Origin, save_profile
from tools.plot_snapshot import capture
from tools.plot_snapshot import read_snapshot, write_snapshot
from tools.orientation import placement_bounds
from tools.project_landscape import load_project_originals, manifest_path, placement_snapshot_path, project_snapshot_dir
from tools.project_settings import Offset, Placement, Project, load_project, project_bounds, resolve_project, save_project
from tools.scan_world import world_identity
from test_landscape import MemoryRCON, RemoteFixture, make_world, snapshot_blocks


class ProjectRCON(MemoryRCON):

  def __init__(self, snapshot, directory, events):
    super().__init__(snapshot, directory)
    self.events = events
    self.closed = False

  def cmd(self, command):
    if command.startswith('place template '):
      self.events.append('restore')
    if command.startswith(('fill ', 'setblock ')) and not command.endswith(' strict'):
      self.events.append('build')
    return super().cmd(command)

  def close(self):
    self.closed = True


class ProjectRemote(RemoteFixture):

  def __init__(self, directory, snapshot, events):
    super().__init__(directory, snapshot)
    self.events = events

  def run(self, settings, arguments, payload=None):
    if arguments[0] == '--scan':
      self.events.append('scan')
      bounds = [list(arguments[1:4]), list(arguments[4:7])]
      self.snapshot = capture(self.directory, bounds)
      self.snapshot['world_identity'] = world_identity(self.directory)
    return super().run(settings, arguments, payload)


class ProjectTests(unittest.TestCase):

  def setUp(self):
    self.temporary = TemporaryDirectory()
    self.addCleanup(self.temporary.cleanup)
    self.root = Path(self.temporary.name)
    profiles_dir, projects_dir = self.root / 'profiles', self.root / 'projects'
    patches = [patch.object(build_settings, 'PROFILES_DIR', profiles_dir),
               patch.object(projects, 'PROFILES_DIR', profiles_dir),
               patch.object(project_settings, 'PROJECTS_DIR', projects_dir),
               patch.object(projects, 'PROJECTS_DIR', projects_dir),
               patch.object(landscape, 'SNAPSHOT_DIR', self.root / 'snapshots')]
    for item in patches:
      item.start()
      self.addCleanup(item.stop)
    self.source = BuildProfile('House style', 'small house', Origin(1000, 75, 2000), {'yard_margin': 4})
    save_profile(self.source)
    self.project = Project('Garden Village', Origin(0, 0, 0), [
      Placement('Front Cottage', self.source.name, Offset(0, 0, 0), 0),
      Placement('Side Cottage', self.source.name, Offset(10, 0, 0), 90),
    ])
    save_project(self.project)
    self.placements = resolve_project(self.project)
    self.directory = self.root / 'world'
    self.bounds = project_bounds(self.placements)
    make_world(self.directory, self.bounds)
    self.original = capture(self.directory, self.bounds)
    self.original['world_identity'] = world_identity(self.directory)
    self.events = []
    self.mc = ProjectRCON(self.original, self.directory, self.events)
    self.remote = ProjectRemote(self.directory, self.original, self.events)
    settings = landscape.SSHSettings('fixture-host', '/fixture/Minecraft')
    for item in (patch.object(landscape, 'ssh_settings', return_value=settings),
                 patch.object(landscape, 'remote_command', side_effect=self.remote.run)):
      item.start()
      self.addCleanup(item.stop)

  def build_project(self):
    with patch.object(build, 'load_connection'), patch('tools.rcon_helper.MinecraftBuilder', return_value=self.mc), redirect_stdout(StringIO()):
      build.run_project(self.project, self.placements)

  def test_offsets_resolve_without_modifying_standalone_profiles(self):
    project = Project('Town', Origin(-39800, 64, 256), [
      Placement('First', self.source.name),
      Placement('Second', self.source.name, Offset(20, 3, -5), -90),
    ])
    placements = resolve_project(project)
    self.assertEqual(placements[0][1].origin, Origin(-39800, 64, 256))
    self.assertEqual(placements[1][1].origin, Origin(-39780, 67, 251))
    self.assertEqual(placements[1][0].alpha, 270)
    placements[0][1].settings['yard_margin'] = 7
    source = build_settings.load_profile(self.source.name)
    self.assertEqual(source.origin, Origin(1000, 75, 2000))
    self.assertEqual(source.settings['yard_margin'], 4)

  def test_json_roundtrip_and_missing_offset_axes_default_to_zero(self):
    loaded = load_project(self.project.name)
    self.assertEqual(loaded, self.project)
    path = project_settings.project_path(self.project.name)
    data = json.loads(path.read_text())
    data['placements'][1]['offset'] = {'x': 20}
    path.write_text(json.dumps(data))
    self.assertEqual(load_project(self.project.name).placements[1].offset, Offset(20, 0, 0))

  def test_duplicate_placement_names_are_rejected(self):
    project = deepcopy(self.project)
    project.placements[1].name = project.placements[0].name
    with self.assertRaisesRegex(ValueError, 'more than once'):
      project.validate()

  def test_all_snapshots_precede_every_component_build(self):
    self.build_project()
    self.assertEqual(self.events[:2], ['scan', 'scan'])
    self.assertTrue(all(index < self.events.index('build') for index, event in enumerate(self.events) if event == 'scan'))
    self.assertTrue(manifest_path(self.project.name).is_file())
    for placement, _ in self.placements:
      self.assertTrue(placement_snapshot_path(self.project.name, placement.name).is_file())
      self.assertFalse(landscape.snapshot_path(placement.name).exists())
    self.assertTrue(self.mc.closed)

  def test_project_reset_restores_overlaps_and_leaves_gaps_untouched(self):
    self.build_project()
    gap = (13, 0, 13)
    self.mc.blocks[gap] = 'minecraft:diamond_block'
    project_settings.project_path(self.project.name).unlink()
    build_settings.profile_path(self.source.name).unlink()
    with patch.object(reset, 'load_connection'), patch('tools.rcon_helper.MinecraftBuilder', return_value=self.mc), redirect_stdout(StringIO()):
      reset.reset_project(self.project.name)
    expected = snapshot_blocks(self.original)
    expected[gap] = 'minecraft:diamond_block'
    self.assertEqual(self.mc.blocks, expected)
    self.assertEqual(self.mc.commands.count('tick unfreeze'), len(self.placements))
    self.assertFalse(self.mc.frozen)

  def test_rebuild_restores_then_captures_before_building(self):
    self.build_project()
    path = placement_snapshot_path(self.project.name, 'Front Cottage')
    first = path.read_bytes()
    self.events.clear()
    self.build_project()
    self.assertEqual(self.events[:4], ['restore', 'restore', 'scan', 'scan'])
    self.assertEqual(self.events[4], 'build')
    _, originals = load_project_originals(self.project.name)
    self.assertNotEqual(originals[0][2], path)
    self.assertEqual(path.read_bytes(), first)

  def test_standalone_road_rebuild_restores_old_plot_and_snapshots_new_coordinates(self):
    profile = BuildProfile('Road', 'road', Origin(0, 0, 0), {'width': 3, 'length': 5})
    with patch.object(build, 'load_connection'), patch('tools.rcon_helper.MinecraftBuilder', return_value=self.mc), redirect_stdout(StringIO()):
      build.run_build(profile)
      original = landscape.load_original('Road')
      profile.origin = Origin(3, 2, 2)
      self.events.clear()
      build.run_build(profile)
    self.assertEqual(self.events[:3], ['restore', 'scan', 'build'])
    snapshot = landscape.load_original('Road')
    self.assertNotEqual(snapshot['id'], original['id'])
    self.assertEqual(snapshot['bounds'], [[3, 1, 2], [5, 3, 6]])
    self.assertEqual(snapshot['profile']['origin'], {'x': 3, 'y': 2, 'z': 2})
    for point, block in snapshot_blocks(original).items():
      self.assertEqual(self.mc.blocks[point], block)
    with redirect_stdout(StringIO()):
      landscape.restore_original(self.mc, snapshot)
    self.assertEqual(self.mc.blocks, snapshot_blocks(self.original))

  def test_snapshot_manifest_keeps_layout_and_rotation(self):
    self.build_project()
    manifest, originals = load_project_originals(self.project.name)
    self.assertEqual(manifest['project']['placements'][1]['alpha'], 90)
    self.assertEqual(manifest['project']['placements'][1]['offset']['x'], 10)
    self.assertEqual([item[0] for item in originals], ['Front Cottage', 'Side Cottage'])
    self.assertNotEqual(originals[0][1]['id'], originals[1][1]['id'])

  def test_failed_restore_stops_before_recapture_and_build(self):
    self.build_project()
    previous = manifest_path(self.project.name).read_bytes()
    self.mc.fail_place = True
    self.events.clear()
    with self.assertRaises(ValueError):
      self.build_project()
    self.assertNotIn('scan', self.events)
    self.assertNotIn('build', self.events)
    self.assertEqual(manifest_path(self.project.name).read_bytes(), previous)

  def test_reset_allows_revised_layout_and_new_snapshots(self):
    self.build_project()
    _, old = load_project_originals(self.project.name)
    with patch.object(reset, 'load_connection'), patch('tools.rcon_helper.MinecraftBuilder', return_value=self.mc), redirect_stdout(StringIO()):
      reset.reset_project(self.project.name)
    self.project.placements[1].offset = Offset(9, 0, 0)
    self.project.placements.append(Placement('Third Cottage', self.source.name, Offset(1, 0, 0)))
    self.placements = resolve_project(self.project)
    expected = snapshot_blocks(self.original)
    for placement, profile in self.placements:
      bounds = placement_bounds(profile, placement.alpha)
      expected.update(snapshot_blocks(capture(self.directory, bounds)))
    self.build_project()
    manifest, new = load_project_originals(self.project.name)
    self.assertEqual(len(new), 3)
    self.assertNotEqual(old[0][1]['id'], new[0][1]['id'])
    self.assertTrue(old[0][2].is_file())
    self.events.clear()
    self.build_project()
    self.assertEqual(self.events[:6], ['restore'] * 3 + ['scan'] * 3)
    with patch.object(reset, 'load_connection'), patch('tools.rcon_helper.MinecraftBuilder', return_value=self.mc), redirect_stdout(StringIO()):
      reset.reset_project(self.project.name)
    self.assertEqual(self.mc.blocks, expected)

  def test_layout_changes_restore_all_previous_placements_automatically(self):
    self.build_project()
    self.project.placements.pop()
    self.project.placements[0].alpha = 180
    self.placements = resolve_project(self.project)
    self.events.clear()
    self.build_project()
    self.assertEqual(self.events[:4], ['restore', 'restore', 'scan', 'build'])
    manifest, originals = load_project_originals(self.project.name)
    self.assertEqual(len(originals), 1)
    self.assertEqual(manifest['project']['placements'][0]['alpha'], 180)

  def test_project_previews_do_not_connect(self):
    args = SimpleNamespace(project=self.project.name, preview=True)
    with patch.object(build, 'load_connection', side_effect=AssertionError('RCON')), patch.object(landscape, 'remote_command', side_effect=AssertionError('SSH')), redirect_stdout(StringIO()) as output:
      build.run_command(args)
    self.assertIn('ALPHA', output.getvalue())
    self.assertIn('Side Cottage', output.getvalue())
    self.build_project()
    with patch.object(reset, 'load_connection', side_effect=AssertionError('RCON')), patch.object(landscape, 'remote_command', side_effect=AssertionError('SSH')), redirect_stdout(StringIO()):
      reset.run_command(args)

  def test_interactive_create_asks_name_origin_and_relative_pose(self):
    answers = ['New Town', '100', '64', '200', '', 'House One', '0', '0', '0', '90',
               'yes', '', 'House Two', '20', '2', '0', '180', 'no']
    with patch.object(sys, 'argv', ['projects.py', 'create']), patch('builtins.input', side_effect=answers), redirect_stdout(StringIO()):
      projects.main()
    project = load_project('New Town')
    self.assertEqual(project.origin, Origin(100, 64, 200))
    self.assertEqual(project.placements[0].profile, self.source.name)
    self.assertEqual(project.placements[0].alpha, 90)
    self.assertEqual(project.placements[1].offset, Offset(20, 2, 0))
    self.assertEqual(project.placements[1].alpha, 180)

  def test_numbered_profile_selection(self):
    save_profile(BuildProfile('Another house', 'small house'))
    with patch('builtins.input', side_effect=['0', '3', '2']), redirect_stdout(StringIO()) as output:
      selected = projects.select_profile()
    self.assertEqual(selected, self.source.name)
    self.assertIn('1. Another house', output.getvalue())
    self.assertIn('2. House style', output.getvalue())
    self.assertIn('Choose a number from 1 to 2.', output.getvalue())

  def test_numbered_profile_selection_defaults_to_current_when_editing(self):
    save_profile(BuildProfile('Another house', 'small house'))
    with patch('builtins.input', return_value='') as question, redirect_stdout(StringIO()):
      self.assertEqual(projects.select_profile(self.source.name), self.source.name)
    question.assert_called_once_with('Source profile number [2]: ')

  def test_project_copy_moves_origin_and_preserves_relative_layout(self):
    path = project_settings.project_path(self.project.name)
    before = path.read_bytes()
    with patch.object(sys, 'argv', ['projects.py', 'copy', self.project.name, 'New Location']), patch('builtins.input', side_effect=['200', '70', '300']), redirect_stdout(StringIO()):
      projects.main()
    copied = load_project('New Location')
    self.assertEqual(copied.origin, Origin(200, 70, 300))
    self.assertEqual(copied.placements, self.project.placements)
    self.assertEqual(path.read_bytes(), before)

  def test_rename_unbuilt_project_without_source_profiles_or_connection(self):
    build_settings.profile_path(self.source.name).unlink()
    with patch.object(sys, 'argv', ['projects.py', 'rename', self.project.name, 'New Town']), redirect_stdout(StringIO()):
      projects.main()
    renamed = load_project('New Town')
    self.assertEqual(renamed.origin, self.project.origin)
    self.assertEqual(renamed.placements, self.project.placements)
    self.assertFalse(project_settings.project_path(self.project.name).exists())
    self.assertFalse(project_snapshot_dir('New Town').exists())

  def test_rename_preserves_snapshots_and_reset_after_pending_layout_edit(self):
    self.build_project()
    self.build_project()
    _, originals = load_project_originals(self.project.name)
    saved = [snapshot_path.read_bytes() for _, _, snapshot_path in originals]
    self.project.origin.y += 5
    save_project(self.project)
    self.events.clear()
    projects.rename_project(self.project.name, 'New Town')
    self.assertEqual(self.events, [])
    self.assertFalse(project_snapshot_dir(self.project.name).exists())
    self.assertEqual(load_project('New Town').origin.y, 5)
    manifest, moved = load_project_originals('New Town')
    self.assertEqual(manifest['project']['name'], 'New Town')
    self.assertEqual(manifest['project']['origin']['y'], 0)
    self.assertEqual([path.read_bytes() for _, _, path in moved], saved)
    with patch.object(reset, 'load_connection'), patch('tools.rcon_helper.MinecraftBuilder', return_value=self.mc), redirect_stdout(StringIO()):
      reset.reset_project('New Town')
    self.assertEqual(self.mc.blocks, snapshot_blocks(self.original))

  def test_rename_rejects_existing_project_or_snapshots(self):
    path = project_settings.project_path(self.project.name)
    original = path.read_bytes()
    for name in ('Other Town', 'Snapshot Town'):
      if name == 'Other Town':
        save_project(Project(name, self.project.origin, self.project.placements))
      else:
        project_snapshot_dir(name).mkdir(parents=True)
      with self.assertRaisesRegex(ValueError, 'already exist'):
        projects.rename_project(self.project.name, name)
      self.assertEqual(path.read_bytes(), original)

  def test_profile_rename_preserves_standalone_snapshot_and_project_reset(self):
    self.build_project()
    self.build_project()
    original = deepcopy(self.original)
    original['profile'] = asdict(self.source)
    write_snapshot(landscape.snapshot_path(self.source.name), original)
    _, before = load_project_originals(self.project.name)
    saved = [path.read_bytes() for _, _, path in before]
    with patch.object(sys, 'argv', ['profiles.py', 'rename', self.source.name, 'Fancy House']), redirect_stdout(StringIO()):
      profiles.main()
    self.assertFalse(build_settings.profile_path(self.source.name).exists())
    self.assertFalse(landscape.snapshot_path(self.source.name).exists())
    renamed = build_settings.load_profile('Fancy House')
    self.assertEqual(renamed.origin, self.source.origin)
    self.assertEqual(renamed.settings, self.source.settings)
    snapshot = read_snapshot(landscape.snapshot_path('Fancy House'))
    self.assertEqual(snapshot['profile']['name'], 'Fancy House')
    self.assertEqual(snapshot['id'], original['id'])
    self.assertEqual(snapshot['runs'], original['runs'])
    project = load_project(self.project.name)
    self.assertEqual([p.profile for p in project.placements], ['Fancy House'] * 2)
    self.assertEqual([p.name for p in project.placements], ['Front Cottage', 'Side Cottage'])
    self.assertEqual(len(resolve_project(project)), 2)
    manifest, after = load_project_originals(self.project.name)
    self.assertEqual([p['profile'] for p in manifest['project']['placements']], ['Fancy House'] * 2)
    self.assertEqual([path.read_bytes() for _, _, path in after], saved)
    with patch.object(reset, 'load_connection'), patch('tools.rcon_helper.MinecraftBuilder', return_value=self.mc), redirect_stdout(StringIO()):
      reset.reset_project(self.project.name)
    self.assertEqual(self.mc.blocks, snapshot_blocks(self.original))

  def test_profile_rename_without_snapshot_updates_project_references(self):
    profiles.rename_profile(self.source.name, 'Fancy House')
    self.assertFalse(landscape.snapshot_path('Fancy House').exists())
    self.assertEqual(load_project(self.project.name).placements[0].profile, 'Fancy House')
    self.assertEqual(build_settings.load_profile('Fancy House').build, 'small house')

  def test_profile_rename_rejects_existing_profile_or_snapshot(self):
    path = build_settings.profile_path(self.source.name)
    original = path.read_bytes()
    for name in ('Other House', 'Snapshot House'):
      if name == 'Other House':
        save_profile(BuildProfile(name, 'small house'))
      else:
        landscape.snapshot_path(name).parent.mkdir(parents=True, exist_ok=True)
        landscape.snapshot_path(name).touch()
      with self.assertRaisesRegex(ValueError, 'already exist'):
        profiles.rename_profile(self.source.name, name)
      self.assertEqual(path.read_bytes(), original)
      self.assertEqual(load_project(self.project.name).placements[0].profile, self.source.name)


if __name__ == '__main__':
  unittest.main()
