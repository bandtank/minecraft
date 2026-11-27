"""Save local RCON connection settings and test authentication and commands."""
import argparse
from getpass import getpass
import sys

from dotenv import dotenv_values, set_key
from rcon.exceptions import EmptyResponse, SessionTimeout, UnexpectedTerminator, WrongPassword
from rcon.source import Client

from tools.build_cli import prompt
from tools.build_settings import Connection, ROOT, load_connection


def prompt_port(existing):
  try:
    default = int(existing or 25575)
  except ValueError:
    default = 25575
  while True:
    port = prompt("RCON port", default, int)
    if 1 <= port <= 65535:
      return port
    print("Choose a port between 1 and 65535.")


def prompt_password(existing):
  while True:
    password = getpass("RCON password (Enter keeps existing): ") or existing
    if password and "\n" not in password and "\r" not in password:
      return password
    print("Enter a nonempty, single-line password.")


def prompt_connection(existing):
  host = prompt("RCON host", existing.get("RCON_HOST") or "127.0.0.1")
  port = prompt_port(existing.get("RCON_PORT"))
  password = prompt_password(existing.get("RCON_PASSWORD"))
  return Connection(host, port, password)


def save_connection(path, connection):
  path.touch(mode=0o600, exist_ok=True)
  path.chmod(0o600)
  settings = {
    "RCON_HOST": connection.host,
    "RCON_PORT": str(connection.port),
    "RCON_PASSWORD": connection.password,
  }
  for key, value in settings.items():
    set_key(path, key, value)
  print("Saved connection settings in .env. Existing environment variables take precedence.")


def setup_connection():
  path = ROOT / ".env"
  existing = dotenv_values(path, interpolate=False)
  connection = prompt_connection(existing)
  save_connection(path, connection)


def check_connection():
  connection = load_connection()
  print(f"Checking RCON at {connection.host}:{connection.port}...")
  client = Client(
    connection.host, connection.port, passwd=connection.password, timeout=5
  )
  try:
    client.connect(login=True)
    response = client.run("list")
    if not response.strip():
      raise ValueError("The server returned an empty response to the connection check.")
  finally:
    client.close()
  print("Connection successful: authenticated and received a command response.")
  print(response)


def create_parser():
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument(
    "--check", action="store_true", help="Test existing settings without changing .env"
  )
  return parser


def main():
  args = create_parser().parse_args()
  try:
    if not args.check:
      setup_connection()
    check_connection()
  except WrongPassword:
    print("Connection failed: RCON password was rejected.", file=sys.stderr)
    return 1
  except (EmptyResponse, SessionTimeout, UnexpectedTerminator, EOFError) as exc:
    print(
      f"Connection failed: incomplete or invalid RCON response ({type(exc).__name__}).",
      file=sys.stderr,
    )
    return 1
  except (ValueError, OSError) as exc:
    print(f"Connection failed: {exc}", file=sys.stderr)
    return 1
  except KeyboardInterrupt:
    print("\nCancelled.", file=sys.stderr)
    return 130
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
