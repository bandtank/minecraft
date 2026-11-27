# Minecraft world-building tools

Reusable build designs, named placement profiles, and the scripts that run the
Minecraft server, update Route 53, and back up the world to OneDrive.

See [INSTALL.md](INSTALL.md) for the complete Ubuntu setup and migration guide.
The server checkout lives at `~/Minecraft`; scripts run directly from the repo.

## Repository layout

```text
~/Minecraft/
  .env                            # Local credentials and service settings (ignored)
  .venv/                          # Shared Python environment (ignored)
  install/
    minecraft.service             # Linked into /etc/systemd/system/
    cron.txt                      # Updater and backup schedules
  src/
    build.py                      # Generic build runner
    connect.py                    # RCON setup and connection check
    profiles.py                   # Create, edit, copy, and list placements
    ip_update.py                  # Route 53 updater
    check_aws.py                  # AWS profile identity check
    mc_onedrive_backup.sh          # OneDrive backup and retention
    tools/                        # Shared code and service stop helper
    builds/
      obsidian-citadel/            # Design source and related modules
  profiles/
    obsidian-citadel.json          # Original placement
  server/                         # Server JAR, worlds, properties (ignored)
  logs/                           # Updater output (*.log ignored)
```

## Connection setup

From the checkout:

```bash
cd ~/Minecraft
source .venv/bin/activate
python -m pip install -r requirements.txt
python src/connect.py
```

The wizard saves `RCON_HOST`, `RCON_PORT`, and `RCON_PASSWORD` in `.env`, then
checks authentication and runs the read-only `list` command. You can also copy
`.env-example` to `.env` and edit it. Existing environment variables take
precedence over the file.

```bash
python src/connect.py --check
```

For tools running on another computer, configure SSH access as described in the
[installation guide](INSTALL.md#8-install-pyenv-python-and-the-build-tools), then
run `ssh -N Minecraft` in another terminal. Use host `127.0.0.1` and port `25575`
with that tunnel.

## Placement profiles

A **build** is reusable source code. A **profile** selects a build and specifies
its location and settings. Multiple profiles can place the same design in
different locations. Every build invocation requires an explicit profile.

```bash
python src/profiles.py
python src/profiles.py create mountain-citadel
python src/profiles.py edit mountain-citadel
python src/profiles.py copy mountain-citadel riverside-citadel
```

Names can include spaces, uppercase letters, Unicode, and punctuation. Quote
names containing spaces or shell characters in commands:

```bash
python src/profiles.py create "Test Castle"
python src/profiles.py copy "Test Castle" "Castle by the River"
python src/build.py --profile "Test Castle" --preview
```

With no arguments, `profiles.py` lists profiles in a fixed-width table containing
profile, build, X, Y, and Z. Explicit `list` works too. Copies are independent
profiles; editing one does not change the original. Profiles live in
`profiles/<name>.json` and can be shared without sharing credentials.

## Run a build

```bash
python src/build.py --profile obsidian-citadel --preview
python src/build.py --profile obsidian-citadel
```

Preview displays settings and affected bounds without connecting to the server.
Project paths resolve from the checkout, regardless of the working directory.

The `obsidian-citadel` profile uses the original location X=-40011, Y=80, Z=152.
This design has a fixed courtyard and keep and requires width and length of at
least 80. Those settings are coordinate spans: 80 includes 81 block positions.
Its origin is the minimum X/Z corner at ground-floor Y; the gate faces +Z.

## Add a build design

Create `src/builds/<build-name>/` with `__init__.py` and `builder.py`. Related
source files belong in the same folder and use relative imports. The runner and
profile wizard discover the design without changes to their own code.

A builder provides:

* `SETTINGS`: setting names mapped to `(prompt label, default value)` pairs.
  Integer, float, and string defaults determine input conversion.
* `validate(profile)`: raise `ValueError` for invalid design settings.
* `bounds(profile)`: return inclusive `(minimum_xyz, maximum_xyz)` tuples.
* `build(mc, profile)`: issue commands through the shared `MinecraftBuilder`.

`profile.origin` contains `x`, `y`, and `z`; `profile.settings` contains the
options. Each builder manages the chunk loading it needs.

Reset and original-landscape restoration are deferred. The legacy
`src/reset_castle.py` has not been migrated to the profile-based tools.

## Server automation

`install/minecraft.service` runs the server from `~/Minecraft/server` and calls
`src/tools/stop_server.sh` for shutdown. `install/cron.txt` runs
`src/ip_update.py` through the shared `.venv` and invokes
`src/mc_onedrive_backup.sh` directly. Both read local settings from `.env`.
The updater log is `logs/ip_update.log`.

Use `.env-example` for the available settings: RCON credentials, AWS profile or
credentials, Route 53 hosted zone/domain/TTL, and the rclone destination and
optional config path. Existing environment variables take precedence. Rclone's
OAuth token remains in its private configuration file.

The backup script discovers the checkout from its own path and archives
`server/`. Retention is configured at the top of the script. The existing
`hourly` tier name is retained, with backups scheduled every six hours; daily
and weekly tiers have their own counts and schedules.
