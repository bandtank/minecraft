"""Placement names stay independent of their selected build designs."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import profiles
from tools import build_settings


class ProfileNameTests(unittest.TestCase):

  def test_create_asks_for_profile_name_before_build_design(self):
    with TemporaryDirectory() as directory:
      folder = Path(directory)
      with patch.object(profiles, 'PROFILES_DIR', folder), patch.object(build_settings, 'PROFILES_DIR', folder):
        args = ['profiles.py', 'create']
        answers = ['Garden Cottage', 'small house', '100', '80', '200', '']
        with patch.object(sys, 'argv', args), patch('builtins.input', side_effect=answers) as inputs, redirect_stdout(StringIO()) as output:
          profiles.main()
        self.assertEqual(inputs.call_args_list[0].args[0], 'Profile name: ')
        self.assertEqual(inputs.call_args_list[1].args[0], 'Build design: ')
        data = json.loads((folder / 'Garden Cottage.json').read_text())
        self.assertEqual(data['name'], 'Garden Cottage')
        self.assertEqual(data['build'], 'small house')
        self.assertFalse((folder / 'small house.json').exists())
        self.assertIn('Profile: Garden Cottage | Build: small house', output.getvalue())

  def test_copy_and_edit_preserve_profile_and_build_names(self):
    with TemporaryDirectory() as directory:
      folder = Path(directory)
      with patch.object(profiles, 'PROFILES_DIR', folder), patch.object(build_settings, 'PROFILES_DIR', folder):
        source = build_settings.BuildProfile('Garden Cottage', 'small house')
        build_settings.save_profile(source)
        args = ['profiles.py', 'copy', 'Garden Cottage', 'Riverside Cottage']
        with patch.object(sys, 'argv', args), patch('builtins.input', side_effect=['100', '', '', '']), redirect_stdout(StringIO()):
          profiles.main()
        args = ['profiles.py', 'edit', 'Riverside Cottage']
        with patch.object(sys, 'argv', args), patch('builtins.input', side_effect=['200', '', '', '']), redirect_stdout(StringIO()):
          profiles.main()
        result = build_settings.load_profile('Riverside Cottage')
        self.assertEqual(result.name, 'Riverside Cottage')
        self.assertEqual(result.build, 'small house')
        self.assertEqual(result.origin.x, 200)
        self.assertEqual(build_settings.load_profile('Garden Cottage').origin.x, 0)


if __name__ == '__main__':
  unittest.main()
