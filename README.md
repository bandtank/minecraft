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
    build.py                      # Capture original plot, then build
    designs.py                     # List and delete reusable build designs
    reset.py                      # Restore the locally captured landscape
    connect.py                    # RCON setup and connection check
    profiles.py                   # Create, edit, copy, and list placements
    projects.py                   # Groups of profiles with relative positions and yaw
    ip_update.py                  # Route 53 updater
    check_aws.py                  # AWS profile identity check
    mc_onedrive_backup.sh          # OneDrive backup and retention
    tools/                        # Shared code and service stop helper
    builds/
      obsidian-citadel/            # Castle design
      small house/                # Cottage and landscaped showcase plot
      road/                       # Configurable rectangular road
  profiles/
    Test Castle.json               # Original citadel placement
  projects/                       # Saved project origins and component layouts
  .snapshots/                     # Profile/project originals on the workstation (ignored)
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
python src/profiles.py create
python src/profiles.py edit mountain-citadel
python src/profiles.py copy mountain-citadel riverside-citadel
```

`create` asks for the profile name first, followed by the build design,
coordinates, and settings. It does not take a name argument.

Names can include spaces, uppercase letters, Unicode, and punctuation. Quote
names containing spaces or shell characters in commands:

```bash
python src/profiles.py create  # Enter Test Castle at the profile-name prompt
python src/profiles.py copy "Test Castle" "Castle by the River"
python src/build.py --profile "Test Castle" --preview
```

With no arguments, `profiles.py` lists profiles in a fixed-width table containing
profile, build, X, Y, and Z. Explicit `list` works too. Copies are independent
profiles; editing one does not change the original. Profiles live in
`profiles/<name>.json` and can be shared without sharing credentials.

Rename a profile without resetting its build:

```bash
python src/profiles.py rename "Test House" "Garden Cottage"
```

This renames the profile and its standalone landscape snapshot, and updates
source-profile references in projects and their saved snapshot manifests.
Project placement names and coordinates stay the same.

## Delete builds, profiles, and projects

```bash
python src/projects.py delete "Old Town"
python src/profiles.py delete "Old House"
python src/designs.py delete "unused design"
```

Deleting a project removes its JSON definition and its entire snapshot folder,
including captures from previous rebuilds. Deleting a profile removes its JSON
definition and standalone snapshot. Deleting a build removes its entire source
folder under `src/builds/`; snapshots belong to profiles and projects, not designs.
These commands leave the Minecraft world unchanged. Reset before deleting if
you want the original landscape restored, because deletion removes those snapshots.
The delete commands also clean matching snapshots if the profile or project
definition was already removed manually.

A profile referenced by a project cannot be deleted until its placements are
removed or the project is deleted. A build referenced by profiles cannot be
deleted until those profiles are removed or changed to another design. The
command lists the references to update. Snapshot manifests do not prevent
deletion.

Run `python src/designs.py` (or `list`) to list available designs.

## Run a build

```bash
python src/build.py --profile "Test Castle" --preview
python src/build.py --profile "Test Castle"
```

Preview displays settings and affected bounds without connecting to the server.
Project paths resolve from the checkout, regardless of the working directory.
Before a real build, the runner captures the original landscape as described
below. Preview does not capture or change anything.

The `Test Castle` profile uses the `obsidian-citadel` design at the original location X=-40011, Y=80, Z=152.
This design has a fixed courtyard and keep and requires width and length of at
least 80. Those settings are coordinate spans: 80 includes 81 block positions.
Its origin is the minimum X/Z corner at ground-floor Y; the gate faces +Z.

## Projects and relative placement

A project combines profiles into an ordered layout. The project stores a world
origin. Each component references a profile and stores its own name, relative
X/Y/Z offset, and `alpha` (horizontal rotation). A profile can appear more than
once, and its standalone coordinates and settings file are not changed.

```bash
python src/projects.py
python src/projects.py create
python src/projects.py edit "Riverside Village"
python src/projects.py copy "Riverside Village" "Hilltop Village"
python src/build.py --project "Riverside Village" --preview
python src/build.py --project "Riverside Village"
python src/reset.py --project "Riverside Village" --preview
python src/reset.py --project "Riverside Village"
```

With no arguments, `projects.py` lists saved projects in a fixed-width table.
`create` asks for the project name, world origin, source profiles, placement
names, offsets, and alpha. `edit` can keep, edit, remove, or add placements.
`copy` keeps the layout and asks for a new world origin.
`rename` changes the project name and moves its landscape snapshots without
changing the world or requiring a reset:

```bash
python src/projects.py rename "Riverside Village" "Riverside Town"
```

For example, `projects/Riverside Village.json` could contain:

```json
{
  "name": "Riverside Village",
  "origin": {"x": -39800, "y": 64, "z": 256},
  "placements": [
    {
      "name": "Baker's House",
      "profile": "Test House",
      "offset": {"x": 0, "y": 0, "z": 0},
      "alpha": 0
    },
    {
      "name": "Blacksmith",
      "profile": "Test House",
      "offset": {"x": 30, "y": 0, "z": 0},
      "alpha": 90
    }
  ]
}
```

`world origin = project origin + component offset`. The project's origin is the
minimum-X/minimum-Z grid anchor, and Y is its reference floor height. Offsets can
be positive or negative. The source profile's standalone origin is ignored
inside the project. Landscaping can extend beyond component anchors; preview
reports the actual overall bounds.

Alpha rotates **clockwise when viewed from above**, keeping the plot's minimum
X/Z corner fixed and leaving Y unchanged. A 180-degree turn keeps the same plot;
90 and 270 degrees swap its X/Z dimensions. Use 0, 90, 180, or 270 degrees. Negative angles and
full turns normalize to the equivalent orientation. A small house starts with
its front door facing -Z; alpha 90 faces it toward +X. Quarter-turns also rotate
stairs, doors, log axes, connected panes, summoned entities, and coordinates in
command blocks. Existing fill, setblock, clone, forceload, and summon commands
are supported; builders using other spatial commands need corresponding
rotation handling.

Before building anything, a project captures every component's **rotated** plot.
Local snapshots are stored at:

```text
.snapshots/projects/<project name>/
  manifest.json
  <placement name>.json.gz
  <capture id>/<placement name>.json.gz  # fresh snapshots on rebuild
```

They are independent of standalone profile snapshots. Capturing all plots first
keeps overlapping components out of each other's original landscape. Builds run
in file order; project reset restores them in reverse order and leaves gaps
between the plots untouched. Reset uses the saved manifest, so it works even if
the project or source profile files have since been removed or edited.

Every project rebuild restores the previous placements, captures fresh snapshots
for the current layout, and then builds. This also handles added, removed, moved,
or rotated components without a separate reset command. Use `projects.py copy`
with a new name and origin to keep another instance of the layout elsewhere.
The manifest points to the current snapshots. `--profile` and `--project` are
mutually exclusive on build/reset; neither has a default.

## Small house showcase

The `small house` design is a furnished 9×11 cottage with cream walls, dark timber
trim, six windows, manually operated front and back doors, a spruce pitched roof,
a brick fireplace, and a smoking chimney. Its lawn has stone paths, clipped
hedges, flower beds, and lantern posts.

Create a named placement and choose **small house** when prompted for the build:

```bash
python src/profiles.py create  # Enter small house at the profile-name prompt
python src/build.py --profile "small house" --preview
```

Choose the coordinates for the demonstration in the profile wizard. The origin
is the minimum X/Z corner of the house floor, and the front door faces -Z.
`yard_margin` defaults to 4, producing a 17×19 plot; the reported bounds include
two blocks below floor level and the chimney cap 12 blocks above it. The build
levels its plot and clears the reported volume. Placement profiles are separate
from the design, so the same house can be demonstrated elsewhere.

Use the targeted landscape reset below for the showcase. Choose the placement
coordinates before the first build; the design does not create a profile
implicitly.

## Rectangular roads

The `road` design creates a rectangle with a configurable `material`, defaulting
to `black_concrete`. Configure `width` (X blocks), `length` (Z blocks), and
`material` when creating or editing its profile. Dimensions default to 5 × 20
blocks. For example:

```json
"settings": {
  "width": 5,
  "length": 40,
  "material": "stone_bricks"
}
```

Profiles without a material setting use `black_concrete`.
The origin's Y is the walking height: the road surface is at
Y − 1, matching the small house's garden paths, with two blocks of clearance.

```bash
python src/profiles.py create  # Choose road as the build design
python src/build.py --profile "Village Road" --preview
python src/build.py --profile "Village Road"
```

Use the profile name you entered in the wizard. Roads support project placement,
quarter-turn rotation, and landscape reset like other builds.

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

## Targeted landscape capture and reset

Build and reset run on your computer. Keep the SSH RCON tunnel open and make
sure both computers have the current repository and dependencies:

```bash
python -m pip install -r requirements.txt
```

Set these values in your computer's `.env`:

```dotenv
SERVER_SSH_HOST=Minecraft
SERVER_REPO_DIR=/home/your_user/Minecraft
# Optional override; otherwise read server/server.properties level-name remotely.
# SERVER_WORLD_DIR=/home/your_user/Minecraft/server/world
```

`SERVER_SSH_HOST` must reach the same server as the RCON connection, using SSH
keys or your SSH agent. `SERVER_REPO_DIR` is the absolute checkout path on that
server. Snapshot SSH sessions disable forwarding so they can coexist with your
existing RCON tunnel.

```bash
python src/build.py --profile "small house" --preview
python src/build.py --profile "small house"
python src/reset.py --profile "small house" --preview
python src/reset.py --profile "small house"
```

On the first real build, the runner:

1. Loads the chunks covered by the design's inclusive `bounds()`.
2. Briefly disables autosaving and flushes the world to disk.
3. Reads only the affected blocks from the server's saved chunk files over SSH.
4. Saves `.snapshots/<profile name>.json.gz` **on your computer**, then resumes
   saving and begins construction. It preserves an already-paused saving state.

Snapshots include air, full block states, and block-entity data such as container
contents and sign text. They contain only the plot, rather than full chunks or a
full-world backup. A failed capture stops construction. Rebuilding either a
standalone profile or a project restores its previous landscape, captures the
current plot, and then builds. This also works after changing coordinates or
dimensions. Copy a profile or project when you want to keep the existing build
and place another instance elsewhere.

Reset uses the saved bounds and world identity, independent of later edits to
the design. It uploads temporary vanilla structure templates, briefly freezes
game ticks, clears the plot, and places the saved blocks and block-entity data.
It restores the previous tick-freeze state and removes the temporary disk files;
the original snapshot stays on your computer for another reset. Mobs summoned
by this build are tagged so reset can remove them without targeting unrelated
animals. Existing mobs, players, biomes, and scheduled ticks are not snapshotted.
Changes caused outside the reported plot are outside the restore volume.

Requires **Java Edition 1.21.5 or newer**, using vanilla `strict` placement to
avoid block and shape updates during restoration. See
[Mojang's command changes](https://www.minecraft.net/en-us/article/minecraft-snapshot-25w02a).
The reader supports the 1.18+ block-state format and detects both the older
Overworld region layout and the
[newer dimension layout](https://www.minecraft.net/en-us/article/minecraft-26-1-snapshot-6).
It accepts legacy `Name`/`Properties` palettes and the compact string or
`id`/`properties` palettes introduced in
[Minecraft 26.3 Snapshot 7](https://www.minecraft.net/en-us/article/minecraft-26-3-snapshot-7),
and writes reset templates using the captured palette format.
Region compression can be gzip, deflate (the normal setting), or uncompressed;
other compression formats report an error before building. The current builds
and snapshot helper target the Overworld.

A landscape snapshot must exist before construction. Builds made before this
feature cannot be reset to their original terrain from the current world data.
The unrelated OneDrive backup schedule remains separate from this workflow.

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
