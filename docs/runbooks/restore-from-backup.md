# Runbook: Restore From Backup

**Applies to:** `dns`, `apps`, `vault`, and `pveLab` (restic repository in Google Drive)
**Last tested:** Nov 25, 2026 (restore drill, see [Drill Results](#drill-results))

## When to Use

- A file, an application's data, or a host's configuration has been lost, damaged, or changed by mistake.
- A guest has been rebuilt with Ansible and needs its application data back.
- The whole homelab is unavailable and data must be recovered from another machine.
- A scheduled restore drill is due (every few months).

## Prerequisites

- SSH access to the host being restored. `pveLab` needs `ssh -t` because its `sudo` asks for a password.
- For a restore without the homelab: a workstation with `restic`, and an rclone remote named `gdrive` authorised for the same Google account.
- The restic repository password, which is in **Bitwarden cloud** and on paper. It is never only in Vaultwarden, so Vaultwarden can be restored when it is down.

## Risks

- **Restored files contain secrets** (the Vaultwarden database, the Cloudflare token in Nginx Proxy Manager's data, `/etc/pve`). Restore into a temporary directory, never into a shared or synced folder, and delete it afterwards.
- **Restoring over live data overwrites it.** Always restore to a temporary directory first, check it, then stop the service and copy it into place.
- **Running services can overwrite restored files.** Stop the Docker Compose stack or service before copying data back.

## Procedure

Every guest and `pveLab` has a wrapper, `hrestic`, that runs restic with the host's repository settings from `/etc/restic/env`.

### 1. Find the snapshot

```bash
sudo hrestic snapshots                    # all hosts
sudo hrestic snapshots --host vault       # one host
sudo hrestic ls latest --host vault       # files in the newest snapshot
```

Snapshots are tagged `tier1`. Use `latest`, or a snapshot ID from the list if the newest copy is already damaged.

### 2. Restore to a temporary directory

```bash
sudo hrestic restore latest --host <host> --target /tmp/restore-test
```

restic recreates the full path under the target, for example `/tmp/restore-test/opt/stacks/vaultwarden/`. To restore a single file or folder, add `--include <path>`.

### 3. Check the restored data

| Host | Check |
|---|---|
| `vault` | Start a throwaway Vaultwarden from the restored data and confirm `/alive` answers (see below) |
| `dns` | `diff` the restored `AdGuardHome.yaml` against the live file |
| `apps` | Confirm `data/` folders for both stacks and `npm/letsencrypt/` are present |
| `pveLab` | Confirm `etc/pve/` contains `storage.cfg`, `qemu-server/`, and `lxc/` |

Vaultwarden check, on `vault`:

```bash
sudo docker run --rm -d --name vw-restore \
  -v /tmp/restore-test/opt/stacks/vaultwarden/data:/data \
  -p 127.0.0.1:8081:80 vaultwarden/server:1.37.5
sleep 5; curl -s http://127.0.0.1:8081/alive; echo
sudo docker logs vw-restore | tail -5
sudo docker stop vw-restore
```

### 4. Put the data back

For an application stack:

```bash
cd /opt/stacks/<stack>
sudo docker compose stop
sudo rsync -a --delete /tmp/restore-test/opt/stacks/<stack>/data/ /opt/stacks/<stack>/data/
sudo docker compose start
```

For AdGuard Home, stop the service, copy `AdGuardHome.yaml` back to `/opt/AdGuardHome/`, and start it again.

For `pveLab`, do not copy `/etc/pve` back wholesale. It is a cluster file system. Use the restored files as a reference and re-create individual guest or storage configurations from them.

### 5. Restore without the homelab

From a workstation, using only Bitwarden cloud and the workstation's rclone remote:

```bash
export RESTIC_REPOSITORY=rclone:gdrive:homelab-restic
restic snapshots                                      # prompts for the password
restic restore latest --host <host> --target ~/restore-test
```

### 6. Clean up

```bash
sudo rm -rf /tmp/restore-test       # on the host
rm -rf ~/restore-test               # on the workstation
```

## Verification

- The service starts and its logs show no database errors.
- `vault`: a client signs in and entries are present.
- `apps`: `https://budget.lab.<domain>` loads with a valid certificate.
- `dns`: the checks in [DNS Is Down](dns-down.md#verification) pass.

## Rollback

Restoring to a temporary directory changes nothing. If data copied into place is wrong, stop the service and restore an older snapshot ID the same way.

## Drill Results

The Phase 7 restore drill was the gate before real passwords and budget data were stored. Times run from starting the restore to a passing check.

| Date | Drill | Result | Time |
|---|---|---|---:|
| Nov 25, 2026 | `vault`: restore and start a throwaway Vaultwarden from the restored data | `/alive` returned a timestamp, no errors in the logs | 1:35 |
| Nov 25, 2026 | `dns`: restore `AdGuardHome.yaml` and compare with the live file | Identical | 0:51 |
| Nov 25, 2026 | Workstation: restore `pveLab` configuration with only Bitwarden cloud and rclone | All expected folders present | 1:53 |

Repeat the drill every few months and add a row.
