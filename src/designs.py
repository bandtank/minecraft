"""List or delete reusable build designs."""
import argparse

from tools.build_settings import list_builds
from tools.catalog import delete_build


def create_parser():
  parser = argparse.ArgumentParser(description=__doc__)
  commands = parser.add_subparsers(dest="command")
  commands.add_parser("list", help="List build designs")
  delete = commands.add_parser("delete", help="Delete an unused build's source folder")
  delete.add_argument("name", help="Build name")
  return parser


def main():
  parser = create_parser()
  args = parser.parse_args()
  try:
    if args.command == "delete":
      delete_build(args.name)
      print(f"Deleted build '{args.name}'.")
    else:
      print(f"{'BUILD':32}")
      print("-" * 32)
      for name in list_builds():
        print(f"{name:32}")
  except (ValueError, OSError) as exc:
    parser.error(str(exc))


if __name__ == "__main__":
  main()
