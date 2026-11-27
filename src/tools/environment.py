"""Load repo-local settings, including quoted exports for shell scripts."""
import argparse
import os
from pathlib import Path
import re
import shlex

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]


def load_environment():
  load_dotenv(ROOT / ".env", interpolate=False)


def require_setting(name):
  value = os.getenv(name)
  if not value:
    raise ValueError(f"Set {name} in .env.")
  return value


def shell_exports(names):
  for name in names:
    if not re.fullmatch(r"[A-Z][A-Z0-9_]*", name):
      raise ValueError(f"Invalid environment variable name: {name}")
    value = os.getenv(name)
    if value is not None:
      print(f"export {name}={shlex.quote(value)}")


def main():
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("--shell", nargs="+", required=True, metavar="NAME")
  args = parser.parse_args()
  load_environment()
  shell_exports(args.shell)


if __name__ == "__main__":
  main()
