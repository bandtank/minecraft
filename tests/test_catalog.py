"""Deleting definitions cleans their snapshots without breaking references."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import designs
import profiles
import projects
from tools import build_settings, landscape, project_settings
from tools.catalog import delete_build, delete_profile, delete_project


class CatalogTests(unittest.TestCase):

  def setUp(self):
    temporary = TemporaryDirectory()
    self.addCleanup(temporary.cleanup)
    self.root = Path(temporary.name)
    for module, attribute, folder in (
      (build_settings, 'BUILDS_DIR', 'builds'),
      (build_settings, 'PROFILES_DIR', 'profiles'),
      (project_settings, 'PROJECTS_DIR', 'projects'),
      (landscape, 'SNAPSHOT_DIR', 'snapshots'),
    ):
      path = self.root / folder
      path.mkdir()
      item = patch.object(module, attribute, path)
      item.start()
      self.addCleanup(item.stop)
    self.design = self.root / 'builds' / 'Fancy Road'
    self.design.mkdir()
    (self.design / 'builder.py').write_text('design source')
    (self.design / 'helper.py').write_text('design helper')
    self.profile = build_settings.profile_path('Town Road')
    self.profile.write_text(json.dumps({'name': 'Town Road', 'build': 'Fancy Road'}))
    self.project = project_settings.project_path('Town')
    self.project.write_text(json.dumps({'placements': [{'profile': 'Town Road'}]}))
    self.original = landscape.snapshot_path('Town Road')
    self.original.write_bytes(b'original landscape')
    self.project_snapshot = self.root / 'snapshots' / 'projects' / 'Town' / 'manifest.json'
    self.project_snapshot.parent.mkdir(parents=True)
    self.project_snapshot.write_text('saved project originals')

  def command(self, module, args):
    with patch.object(sys, 'argv', [module.__name__ + '.py', *args]), redirect_stdout(StringIO()) as output:
      module.main()
    return output.getvalue()

  def test_delete_commands_remove_definitions_and_their_snapshots(self):
    older = self.project_snapshot.parent / 'older-capture' / 'Road.json.gz'
    older.parent.mkdir()
    older.write_bytes(b'previous capture')
    self.assertIn("Deleted project 'Town'", self.command(projects, ['delete', 'Town']))
    self.assertFalse(self.project.exists())
    self.assertTrue(self.profile.exists())
    self.assertFalse(self.project_snapshot.parent.exists())
    self.assertEqual(self.original.read_bytes(), b'original landscape')
    self.assertIn("Deleted profile 'Town Road'", self.command(profiles, ['delete', 'Town Road']))
    self.assertFalse(self.profile.exists())
    self.assertIn("Deleted build 'Fancy Road'", self.command(designs, ['delete', 'Fancy Road']))
    self.assertFalse(self.design.exists())
    self.assertFalse(self.original.exists())

  def test_delete_cleans_snapshots_left_after_manual_definition_removal(self):
    self.project.unlink()
    self.profile.unlink()
    delete_project('Town')
    delete_profile('Town Road')
    self.assertFalse(self.project_snapshot.parent.exists())
    self.assertFalse(self.original.exists())

  def test_delete_without_snapshots_and_preserve_unrelated_snapshots(self):
    self.original.unlink()
    snapshots = self.project_snapshot.parent
    self.project_snapshot.unlink()
    snapshots.rmdir()
    other = landscape.snapshot_path('Other Road')
    other.write_bytes(b'unrelated original')
    delete_project('Town')
    delete_profile('Town Road')
    self.assertEqual(other.read_bytes(), b'unrelated original')

  def test_referenced_definitions_report_users_without_deleting_files(self):
    with self.assertRaisesRegex(ValueError, 'used by projects: Town'):
      delete_profile('Town Road')
    with self.assertRaisesRegex(ValueError, 'used by profiles: Town Road'):
      delete_build('Fancy Road')
    self.assertTrue(self.profile.exists())
    self.assertTrue(self.project.exists())
    self.assertTrue((self.design / 'helper.py').exists())
    self.assertTrue(self.original.exists())
    self.assertTrue(self.project_snapshot.exists())

  def test_missing_names_and_parent_paths(self):
    for delete in (delete_build, delete_profile, delete_project):
      with self.subTest(delete=delete.__name__), self.assertRaisesRegex(ValueError, 'not found'):
        delete('Missing')
      with self.subTest(delete=delete.__name__), self.assertRaises(ValueError):
        delete('../profiles')
    self.assertTrue(self.profile.exists())

  def test_build_list_is_the_default(self):
    for arguments in ([], ['list']):
      output = self.command(designs, arguments)
      self.assertIn('BUILD', output)
      self.assertIn('Fancy Road', output)


if __name__ == '__main__':
  unittest.main()
