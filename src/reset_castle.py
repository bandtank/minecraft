from tools.build_cli import parser_for, read_profile, show_preview
from tools.build_settings import load_connection


def main():
  parser = parser_for("Clear a castle area and replace its terrain with dirt and grass.", reset=True)
  args = parser.parse_args()
  profile = read_profile(parser, args)
  show_preview(profile, reset=True)
  if args.preview:
    return
  if not args.yes:
    try:
      answer = input(f"Type '{profile.name}' to reset this area: ").strip()
    except (EOFError, KeyboardInterrupt):
      answer = ""
    if answer != profile.name:
      print("Reset cancelled.")
      return
  try:
    connection = load_connection()
  except (ValueError, OSError) as exc:
    parser.error(str(exc))
  from tools.rcon_helper import MinecraftBuilder

  low, high = profile.reset_bounds
  x1, _, z1 = low
  x2, top, z2 = high
  y = profile.origin.y
  mc = MinecraftBuilder(connection.host, connection.port, connection.password)
  try:
    mc.forceload(x1, z1, x2, z2, enable=True)
    print("Clearing structure above ground...")
    mc.safe_fill(x1, y, z1, x2, top, z2, "air")
    print("Replacing underground terrain with dirt and grass...")
    mc.safe_fill(x1, low[1], z1, x2, y - 2, z2, "dirt")
    mc.safe_fill(x1, y - 1, z1, x2, y - 1, z2, "grass_block")
    print("Reset complete!")
  finally:
    try:
      mc.forceload(x1, z1, x2, z2, enable=False)
    finally:
      mc.close()


if __name__ == "__main__":
  main()
