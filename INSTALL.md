# Ubuntu Minecraft server installation

This guide rebuilds the setup recorded in [history.txt](history.txt), using the
current scripts in this repository. Run server commands as `anthony` unless a
step says otherwise; use `sudo` for system changes.

The history records commands, including failed attempts, but not their output or
the final service file. The service in `install/minecraft.service` is reconstructed
for this layout. All project scripts run directly from this checkout; service
registration and user credentials remain in their normal system locations.

## 1. Paths and prerequisites

| Item | Value |
| --- | --- |
| Ubuntu user | `anthony` |
| Public hostname | `minecraft.andriano.xyz` |
| Minecraft server directory | `/home/anthony/Minecraft/server` |
| This repository (build tools and install files) | `/home/anthony/Minecraft` |
| Route 53 updater | `/home/anthony/Minecraft/src/ip_update.py` |
| Minecraft service | `/etc/systemd/system/minecraft.service` |
| Screen session | `minecraft`, owned by `anthony` |
| Backup script | `/home/anthony/Minecraft/src/mc_onedrive_backup.sh` |
| OneDrive destination | `onedrive:MinecraftBackups` |
| Game / RCON ports | TCP `25565` / TCP `25575` |

You need the server's LAN address, an SSH public key, AWS
credentials and hosted-zone settings, and access to the OneDrive account. Use a
supported Ubuntu release with the Java package required by your Minecraft
version. The recorded server used OpenJDK 25.

## 2. Create the user and install packages

From the initial administrator account, create `anthony` if it does not already
exist:

```bash
sudo adduser anthony
sudo usermod -aG sudo anthony
```

Log in as `anthony`, then update Ubuntu and install the utilities used in the
history, plus the tools needed by this guide:

```bash
sudo apt update
sudo apt upgrade
sudo apt install -y curl unzip git vim net-tools screen htop openssh-server ufw cron python3-venv rclone
sudo apt install -y openjdk-25-jdk-headless
java -version
git clone https://github.com/bandtank/minecraft.git ~/Minecraft
mkdir -p ~/Minecraft/server ~/Minecraft/logs
cd ~/Minecraft
cp .env-example .env
chmod 600 .env
vi .env
```

If Ubuntu does not provide `openjdk-25-jdk-headless`, install a Java runtime
compatible with the chosen server release before continuing. Do not substitute
an older runtime without checking the server's requirement.

Set Vim as the default editor:

```bash
sudo update-alternatives --config editor
```

Choose Vim from the menu. Add these lines to both `~/.bashrc` and `~/.profile`
if they are not already set:

```bash
export EDITOR=vi
export VISUAL=vi
```

Apply them to the current shell:

```bash
source ~/.profile
```

## 3. Enable SSH with key authentication

```bash
sudo systemctl enable --now ssh
sudo ufw allow OpenSSH
mkdir -p ~/.ssh
chmod 700 ~/.ssh
vi ~/.ssh/authorized_keys
chmod 600 ~/.ssh/authorized_keys
```

Paste the client computer's **public** key into `authorized_keys`, one key per
line. Keep the private key on the client. From that client, verify key login
using the server's LAN address before disabling password authentication:

```bash
ssh -i ~/.ssh/minecraft.pem anthony@SERVER_LAN_IP
```

On the server, create `/etc/ssh/sshd_config.d/00-minecraft.conf`:

```bash
sudo vi /etc/ssh/sshd_config.d/00-minecraft.conf
```

```text
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication no
```

Validate and reload SSH, then test another login:

```bash
sudo sshd -t
sudo systemctl reload ssh
sudo sshd -T | grep -E 'pubkeyauthentication|passwordauthentication|kbdinteractiveauthentication'
```

Ubuntu loads configuration snippets early, and most SSH options use the first
value found. Check the effective output rather than assuming a later setting
wins. See the [Ubuntu OpenSSH documentation](https://ubuntu.com/server/docs/how-to/security/openssh-server/).

## 4. Configure networking

In UniFi, reserve the server's LAN address and set its local DNS record to
`minecraft.andriano.xyz`. In Route 53, use an A record for the same hostname;
the updater in the next section maintains its public IPv4 address.

Forward these TCP ports from the router to the server:

| External port | Server port | Purpose |
| --- | --- | --- |
| `22` | `22` | SSH |
| `25565` | `25565` | Minecraft Java |

Do not forward RCON port `25575`. Local build tools will reach it through an SSH
tunnel. Enable the server firewall after the SSH rule is in place:

```bash
sudo ufw allow 25565/tcp
sudo ufw enable
sudo ufw status
ip route show default
```

The history also contains RCON rules for `192.168.1.0/24` and `192.168.4.0/24`.
They are only needed for direct LAN RCON access; the tunnel setup does not need
those rules.

## 5. Configure AWS CLI and Route 53 updates

### AWS CLI

For an x86-64 Ubuntu server:

```bash
mkdir -p ~/Downloads/aws-cli
cd ~/Downloads/aws-cli
curl -fsSL https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip -o awscliv2.zip
unzip awscliv2.zip
sudo ./aws/install
aws --version
```

For ARM64, use `awscli-exe-linux-aarch64.zip`. For an existing AWS CLI v2 install,
use `sudo ./aws/install --update`. These are the supported archive installation
steps from the [AWS CLI installation guide](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html);
the unsuccessful `apt install aws...` commands in the history are not needed.

### Updater source and credentials

The updater belongs at `~/Minecraft/src/ip_update.py` and uses the shared
`~/Minecraft/.venv`. Set up that environment in section 8 before testing the
updater. There is no separate updater checkout or virtual environment.

Set these values in the checkout's `.env`:

| Variable | Purpose |
| --- | --- |
| `AWS_PROFILE` | AWS profile used by the updater and identity check |
| `ROUTE53_HOSTED_ZONE_ID` | Hosted zone containing the Minecraft DNS record |
| `ROUTE53_DOMAIN` | Fully qualified hostname to update |
| `ROUTE53_TTL` | Record TTL in seconds; defaults to `300` |

For profile-based credentials, configure the same name used by `AWS_PROFILE`:

```bash
aws configure --profile your_aws_profile
aws sts get-caller-identity --profile your_aws_profile
```

Alternatively, set `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, and, when
applicable, `AWS_SESSION_TOKEN` in `.env`. Omit `AWS_PROFILE` if you are not using
a named profile. Both Python scripts load `.env` before creating an AWS session
and use the SDK's normal credential selection. Existing environment variables
take precedence over `.env`.

SSO and temporary credentials expire; scheduled jobs need credentials that
remain available or are refreshed. See [AWS SSO configuration](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html).

After creating the shared virtual environment in section 8, test the updater
with the same executable and working directory cron will use:

```bash
cd /home/anthony
/home/anthony/Minecraft/.venv/bin/python /home/anthony/Minecraft/src/ip_update.py
getent ahostsv4 minecraft.andriano.xyz
```

Check the record in the Route 53 console as well: the LAN DNS override may return
the private address locally. The updater should use absolute paths or paths
relative to its own source file, rather than relying on an interactive shell's
working directory.

## 6. Install the Minecraft server and this repository

Everything lives beneath the `~/Minecraft` checkout created in section 2:

```text
~/Minecraft/
  .env
  .venv/
  install/
    cron.txt
    minecraft.service
  src/
    check_aws.py
    projects.py
    reset.py
    ip_update.py
    mc_onedrive_backup.sh
    tools/
      stop_server.sh
  server/
    server.jar
    server.properties
    world/
  logs/
    ip_update.log
```

The `server/` directory and temporary `.backups/` archives are ignored by Git.
The backup script archives `server/`, not the checkout or its Python environment.

```bash
cd ~/Minecraft/server
```

For an existing world, copy the complete server directory here while the old
server is stopped, including world folders, `server.properties`, player lists,
and `server.jar`. Keep the server version compatible with that world.

For a new server, obtain the Java server JAR from the
[official Minecraft download page](https://www.minecraft.net/en-us/download/server)
and save it as `~/Minecraft/server/server.jar`. Run it once:

```bash
cd ~/Minecraft/server
/usr/bin/java -Xms2G -Xmx2G -jar server.jar nogui
```

Read the generated `eula.txt` and the linked EULA. If you agree, edit it to set
`eula=true`:

```bash
vi eula.txt
vi server.properties
```

Set or update these properties; replace the password placeholder with your own
RCON password:

```properties
server-port=25565
server-ip=
enable-rcon=true
rcon.port=25575
rcon.password=YOUR_RCON_PASSWORD
```

The existing citadel design also uses command blocks. Set
`enable-command-block=true` if you want its command-block controls to work.
Keep `server-ip` empty so the server can listen on its interfaces; firewall and
router rules control access to RCON.

Start it manually to confirm Java and world loading work:

```bash
/usr/bin/java -Xms2G -Xmx2G -jar server.jar nogui
```

Wait for the startup completion message, then enter `stop` in the Minecraft
console before creating the service.

## 7. Install the Minecraft service

The history identifies `/etc/systemd/system/minecraft.service`, the `minecraft`
Screen session, and Java arguments `-Xms8G -Xmx32G`. It does not contain the final
unit file. The example here keeps those values; reduce the memory settings if
the server cannot comfortably provide that much RAM.

The unit and stop helper are tracked in the repository:

* `~/Minecraft/install/minecraft.service`
* `~/Minecraft/src/tools/stop_server.sh`

The unit uses `/home/anthony/Minecraft/server` as its working directory and calls
the helper directly from the checkout. Edit the tracked unit if you need a
different username, checkout path, or Java memory settings:

```bash
vi ~/Minecraft/install/minecraft.service
```

Register it with a symlink, so the repo remains the source of the service file:

```bash
sudo ln -sfn /home/anthony/Minecraft/install/minecraft.service /etc/systemd/system/minecraft.service
```

Uppercase `-DmS` keeps Screen in the foreground for systemd to track, while the
Minecraft console remains detached. This differs from the lowercase `-dmS`
experiments in the history. See the [Screen invocation manual](https://www.gnu.org/software/screen/manual/html_node/Invoking-Screen.html).
The stop helper waits for shutdown after sending `stop`, as required for a
synchronous [systemd stop command](https://www.freedesktop.org/software/systemd/man/252/systemd.service.html).

Enable and verify the service:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now minecraft.service
systemctl is-enabled minecraft.service
systemctl status minecraft.service
screen -ls
tail -n 30 ~/Minecraft/server/logs/latest.log
```

Attach as `anthony`:

```bash
screen -r minecraft
```

Detach with **Ctrl+A**, then **D**. Do not use `exit` or Ctrl+C to detach from the
Minecraft console. The backup script expects this session to belong to
`anthony`, so leave `SCREEN_PREFIX=""` in that script for this service.

Useful service commands:

```bash
sudo systemctl stop minecraft.service
sudo systemctl start minecraft.service
sudo systemctl restart minecraft.service
systemctl cat minecraft.service
sudo journalctl -u minecraft.service -n 50 --no-pager
```

## 8. Install pyenv, Python, and the build tools

Install the Python build dependencies used in the history:

```bash
sudo apt install -y make build-essential libssl-dev zlib1g-dev libbz2-dev libreadline-dev libsqlite3-dev wget curl llvm libncurses-dev xz-utils tk-dev libxml2-dev libxmlsec1-dev libffi-dev liblzma-dev
curl -fsSL https://pyenv.run | bash
```

Add these lines once to `~/.bashrc` and your Bash login file (`~/.profile` on a
standard Ubuntu account):

```bash
export PYENV_ROOT="$HOME/.pyenv"
[[ -d "$PYENV_ROOT/bin" ]] && export PATH="$PYENV_ROOT/bin:$PATH"
eval "$(pyenv init - bash)"
```

Start a new login shell, then install the repository's Python version:

```bash
exec bash -l
cd ~/Minecraft
pyenv install -s 3.14.6
pyenv local 3.14.6
python --version
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The version comes from this repository's `.python-version`; the different
versions attempted in the history are superseded by that setting. Follow the
[pyenv shell setup](https://github.com/pyenv/pyenv#installation) if the command is
not available in a new shell. Cron uses explicit executable paths and does not
need pyenv shell initialization.

For tools running directly on the server:

```bash
python src/connect.py
```

Enter `127.0.0.1`, port `25575`, and the password from `server.properties`. The
command saves `.env`, authenticates with RCON, and runs the read-only `list`
command. Then verify the profile tools without building anything:

```bash
python src/check_aws.py
python src/connect.py --check
python src/profiles.py
python src/build.py --profile "Test Castle" --preview
```

For tools running on another computer, install the repository dependencies there
and add this entry to that computer's `~/.ssh/config`:

```ssh-config
Host Minecraft
  HostName minecraft.andriano.xyz
  User anthony
  IdentityFile ~/.ssh/minecraft.pem
  LocalForward 25575 127.0.0.1:25575
  ServerAliveInterval 60
  ServerAliveCountMax 3
```

Use the actual private-key path. Start `ssh -N Minecraft` in another terminal
before running `python src/connect.py` or a build on that computer. The same
loopback host and port reach the server through the tunnel.

### Workstation landscape snapshots

For build/reset commands run from your computer, keep the checkout on both
machines current and install `requirements.txt` in both virtual environments.
The added `nbtlib` dependency is needed by the server-side world reader as well
as the workstation's snapshot tools.

In your computer's `.env`, configure SSH access to the same server as RCON:

```dotenv
SERVER_SSH_HOST=Minecraft
SERVER_REPO_DIR=/home/anthony/Minecraft
# Optional if server.properties level-name does not identify the intended world.
# SERVER_WORLD_DIR=/home/anthony/Minecraft/server/world
```

Start the RCON tunnel as above. Before its first build, each placement gets a
compressed original-landscape snapshot in your computer's `.snapshots/` folder.
No full backup or server shutdown is involved. Reset uses temporary vanilla
structure templates and briefly freezes game ticks while restoring the plot.
This requires Minecraft Java Edition 1.21.5+ for `strict` placement.

```bash
python src/build.py --profile "small house" --preview
python src/build.py --profile "small house"
python src/reset.py --profile "small house" --preview
python src/reset.py --profile "small house"
```

Create that placement profile and select its coordinates first. Reset restores
blocks and block-entity data inside the captured bounds; it does not rewind
players, existing mobs, or the whole world. See the
[landscape workflow](README.md#targeted-landscape-capture-and-reset) for details.

### Projects

Use `python src/projects.py create` to assemble profiles at offsets from a stored
project origin. Each placement can have alpha 0, 90, 180, or 270 degrees. Existing
profile files keep their standalone coordinates. Project previews work without
a server connection:

```bash
python src/projects.py
python src/build.py --project "Riverside Village" --preview
python src/build.py --project "Riverside Village"
python src/reset.py --project "Riverside Village" --preview
python src/reset.py --project "Riverside Village"
```

Create the named project before using those build commands. All component
snapshots are captured before construction and stored separately in the
workstation's `.snapshots/projects/` directory. See the
[project layout guide](README.md#projects-and-relative-placement) for the JSON
format and orientation convention.

## 9. Connect rclone to OneDrive

As `anthony`, start the configuration wizard:

```bash
rclone version
rclone config
```

Create a remote named **`onedrive`**, choose the Microsoft OneDrive storage type,
and select the correct account/drive. If the server has a browser, complete the
normal authorization flow. On a headless server, answer **No** to browser
authentication and follow the wizard's instructions. On a computer with a
browser and rclone installed, run:

```bash
rclone authorize "onedrive"
```

Paste the resulting authorization token into the server's configuration prompt.
This replaces the history's manual `/tmp/token` experiments. See rclone's
[headless setup](https://rclone.org/remote_setup/) and
[OneDrive configuration](https://rclone.org/onedrive/) instructions.

Verify the configuration and remote:

```bash
rclone config file
chmod 600 /home/anthony/.config/rclone/rclone.conf
rclone lsd onedrive:
rclone about onedrive:
```

The backup script defaults to `$HOME/.config/rclone/rclone.conf`. If
`rclone config file` reports another path, set `RCLONE_CONFIG` in `.env` to that
absolute path. The token stays in rclone's private configuration file.

## 10. Configure and test the backup script

Run the tracked script directly; do not copy it into the home directory:

```bash
vi ~/Minecraft/.env
```

Set `RCLONE_REMOTE` to your backup destination. Optional `RCLONE_CONFIG` selects
the rclone credentials file. The script reads `.env` through the repo's shared
Python environment, so install the requirements in section 8 first. It does not
source `.env` as shell code.

Paths and Screen settings remain at the top of the script:

| Setting | Expected value |
| --- | --- |
| `SERVER_DIR` | `/home/anthony/Minecraft/server` |
| `SCREEN_SESSION` | `minecraft` |
| `SCREEN_PREFIX` | Empty; the service runs as `anthony` |

Retention is a **count per tier**, set by `KEEP_HOURLY`, `KEEP_DAILY`, and
`KEEP_WEEKLY`. The `hourly` tier keeps its existing name and remote directory,
but is scheduled every six hours:

| Tier / remote folder | Schedule | Default number retained |
| --- | --- | --- |
| `hourly` | 00:00, 06:00, 12:00, 18:00 | 24 |
| `daily` | Every day at 03:15 | 14 |
| `weekly` | Sunday at 04:30 | 6 |

These times use the **server's timezone**; inspect it with `timedatectl`.

Run one backup manually before installing cron:

```bash
screen -ls
bash ~/Minecraft/src/mc_onedrive_backup.sh hourly
tail -n 30 ~/Minecraft/server/logs/latest.log
rclone lsf YOUR_BACKUP_REMOTE/hourly --files-only
```

Replace `YOUR_BACKUP_REMOTE` with the destination configured in `.env`.
Confirm the Minecraft log shows saving disabled, the world saved, and saving
re-enabled. The script resumes saving before uploading. A successful run leaves
the archive on OneDrive and removes its temporary local archive. It also applies
retention to the selected tier.

In the commands below, replace `YOUR_BACKUP_REMOTE` with `RCLONE_REMOTE` from
`.env`. Check one uploaded archive by downloading its actual filename to a test
folder:

```bash
mkdir -p ~/Downloads/minecraft-backup-check
rclone copyto YOUR_BACKUP_REMOTE/hourly/ARCHIVE_NAME.tar.gz ~/Downloads/minecraft-backup-check/backup.tar.gz
tar -tzf ~/Downloads/minecraft-backup-check/backup.tar.gz | head -n 20
```

Confirm that the listing contains `server.properties`, the world data, and other
server files. `logs/*` and `cache/*` are excluded by the script.

## 11. Install the cron jobs

Use **anthony's crontab**, matching the service owner, AWS credentials, and rclone
configuration. The source schedule is [install/cron.txt](install/cron.txt).

```bash
sudo systemctl enable --now cron
crontab -e
```

Add the entries from `install/cron.txt` to the existing crontab. When migrating,
replace the old updater and backup entries rather than leaving both sets active:

```cron
@reboot sleep 60 && /home/anthony/Minecraft/.venv/bin/python /home/anthony/Minecraft/src/ip_update.py >> /home/anthony/Minecraft/logs/ip_update.log 2>&1
*/5 * * * * /home/anthony/Minecraft/.venv/bin/python /home/anthony/Minecraft/src/ip_update.py >> /home/anthony/Minecraft/logs/ip_update.log 2>&1
0 */6 * * * /bin/bash /home/anthony/Minecraft/src/mc_onedrive_backup.sh hourly >/dev/null 2>&1
15 3 * * * /bin/bash /home/anthony/Minecraft/src/mc_onedrive_backup.sh daily >/dev/null 2>&1
30 4 * * 0 /bin/bash /home/anthony/Minecraft/src/mc_onedrive_backup.sh weekly >/dev/null 2>&1
```

Verify installation:

```bash
crontab -l
tail -n 30 ~/Minecraft/logs/ip_update.log
rclone lsf YOUR_BACKUP_REMOTE/hourly --files-only
```

The updater runs five-minute checks plus a startup check after 60 seconds.
Backup cron entries discard output; run the script manually to see errors when
diagnosing a missing backup.

## 12. Move an existing installation

If the server currently lives under `~/Projects/minecraft`, stop it before
copying its data into the new checkout:

```bash
sudo systemctl stop minecraft.service
mkdir -p ~/Minecraft/server ~/Minecraft/logs
cp -a ~/Projects/minecraft/. ~/Minecraft/server/
```

Register the repo's unit using the symlink command in section 7, then reload
systemd and start the service:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now minecraft.service
systemctl cat minecraft.service
```

Use the shared `.venv` from section 8 and replace the old crontab entries with
`install/cron.txt`. The updater source is now `src/ip_update.py`; its dependencies
are included in the root `requirements.txt`. Test the updater and backup using their new paths before
removing the old project directories or home-directory backup script. Neither
service nor cron should reference `~/Projects` after migration.

## 13. Verify after reboot

```bash
sudo reboot
```

Reconnect after boot and check:

```bash
systemctl is-active ssh minecraft.service cron
screen -ls
tail -n 30 ~/Minecraft/server/logs/latest.log
tail -n 30 ~/Minecraft/logs/ip_update.log
crontab -l
```

Verify an actual Minecraft client can join `minecraft.andriano.xyz`, the Route 53
record matches the public address, and a scheduled backup appears on OneDrive
after the next six-hour boundary. From an activated build-tools environment,
`python src/connect.py --check` should also succeed.
