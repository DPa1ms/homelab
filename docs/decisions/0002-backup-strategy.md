# ADR 0002: Backup Strategy

**Date:** 11/19/26
**Status:** Accepted, implemented Nov 25, 2026 (Phase 7)
**Decision:** Encrypted off-site backups to Google Drive using restic and rclone

## Context

The homelab runs on a single physical host with one 512 GB NVMe drive. A dedicated 2 TB internal HDD was originally planned for backups, but it has not been purchased.

The data the homelab protects has a relatively low impact if lost:

- Passwords in Vaultwarden change infrequently.
- Budget entries in Actual Budget can be re-entered manually.
- Infrastructure configuration is stored in Git and can be rebuilt with Ansible and Docker Compose.

The backup requirements are:

- Survive failure of the NVMe drive or the entire host.
- Recovery point objective of 3–7 days or better.
- Retention of approximately one month.
- Encryption before data leaves the homelab.
- Low cost and low maintenance.

## Decision 1: Rebuild Infrastructure, Back Up Data

Servers are rebuilt from the Git repository rather than restored from full images whenever possible.

Backups are split into two tiers:

| Tier | Contents | Schedule | Retention | Estimated Size |
|---|---|---|---|---:|
| 1 — Application data | Vaultwarden data, Actual Budget data, Nginx Proxy Manager data and certificates, AdGuard Home configuration, Proxmox host configuration | Daily | 7 daily, 4 weekly | < 1 GB total |
| 2 — Guest images (optional) | Proxmox backups of `dns`, `apps`, and `vault` | Weekly | 2 on `local`, 4 in Google Drive | ~16–28 GB total |

The `tmpl-debian` template, Docker images, application logs, and the AdGuard Home query log are excluded because they can be rebuilt or are not needed.

Size estimates will be replaced with measured values after the first week of backups.

### Consequences

- Recovery point is 1 day for application data and 7 days for guest images, better than the 3–7 day requirement.
- Recovering a guest from Tier 1 alone requires rebuilding it with Ansible first, which takes longer than restoring an image.
- Tier 2 images do not deduplicate well because they are compressed, so each weekly copy counts at nearly full size.

## Decision 2: Google Drive as the Backup Destination

Backups are stored in Google Drive instead of a local backup disk.

### Reasons

- Off-site storage protects against drive failure, host failure, theft, and physical damage.
- An existing Google account provides 15 GB of free storage, and the 100 GB plan is inexpensive.
- No additional hardware is required.

### Storage Plan

- Tier 1 only: the free 15 GB is sufficient, but it is shared with Gmail and Google Photos.
- Tier 1 and Tier 2: the 100 GB plan provides comfortable headroom.

### Alternatives Considered

- **Internal 2 TB HDD:** Not selected as the primary destination because it shares the host's physical risks. It remains an option for faster local restores.
- **S3-compatible object storage:** A strong option with immutability features, but adds another account and billing relationship.
- **Proxmox Backup Server:** Not selected because it requires dedicated storage and is more than this homelab needs.

## Decision 3: restic with rclone

restic performs the backups and uses rclone to reach Google Drive.

### Reasons

- restic encrypts all data on the host before upload.
- restic deduplicates and compresses data.
- `restic forget --prune` applies the retention policy automatically.
- rclone provides a well-supported Google Drive backend.

### Configuration

- rclone uses the `drive.file` scope, so it can only access files it created. It currently uses rclone's shared client ID; see [Implementation Notes](#implementation-notes-phase-7).
- A custom client ID must not be left in Google's "Testing" mode, because its token expires after 7 days and would silently stop unattended backups.
- `use_trash = false` is set in `rclone.conf` so pruned data frees storage instead of filling the trash.
- Retention: each host runs `restic forget --host <self> --keep-daily 7 --keep-weekly 4` after its backup. `pveLab` runs `restic prune` once a week for the whole repository.
- Integrity: `restic check --read-data-subset=5%` runs weekly on `pveLab`, after the prune.
- Backups run from systemd timers deployed by the Ansible `restic_backup` role.
- Each host reports to its own healthchecks.io check, which emails when a backup fails or does not run.

### Alternatives Considered

- **rclone sync with rclone crypt:** Not selected because encryption, retention, and error handling would all need custom scripts.

## Decision 4: Credential Protection

- The restic repository password is stored in Bitwarden cloud and on paper, never only in Vaultwarden, so Vaultwarden can be restored even when it is unavailable.
- `rclone.conf` and restic password files are readable only by root and are excluded from Git.
- The Google account uses multi-factor authentication.

## Implementation Notes (Phase 7)

These choices were made while building the backups and differ from, or add to, the original plan.

### One shared repository

All four hosts (`dns`, `apps`, `vault`, `pveLab`) back up into a single restic repository, `rclone:gdrive:homelab-restic`. restic records the host name on each snapshot, so retention is applied per host, and identical data across hosts is stored once.

**Trade-off:** every host holds the same repository password and Google token, so a compromised guest could read or delete every host's backups, not just its own. This is accepted for this homelab's risk level and listed under [Risks](#risks).

### Stopping containers instead of `sqlite3 .backup`

The plan was to copy each SQLite database with `sqlite3 .backup` while the application kept running. Instead, the backup script stops the host's Docker Compose stacks, runs the backup, and starts them again. A shell trap restarts the stacks even if the backup fails.

- Simpler: one method for every application, no per-database commands.
- Always consistent: nothing is writing while files are copied.
- Cost: Nginx Proxy Manager and Actual Budget are unavailable for about a minute at 02:20, and Vaultwarden for a few seconds at 02:40.

### Schedule

| Host | Daily backup | Stacks stopped |
|---|---|---|
| `dns` | 02:00 | — |
| `siem` | 02:10 | — |
| `apps` | 02:20 | `npm`, `actual` |
| `vault` | 02:40 | `vaultwarden` |
| `mon` | 02:50 | `uptime-kuma` |
| `pveLab` | 03:00 | — |
| `pveLab` (prune and check) | Sunday 04:00 | — |

Times are local. All guests use the same timezone as `pveLab` (`common_timezone` in the inventory), so schedules and logs line up. Each timer adds up to 5 minutes of random delay, and `restic --retry-lock 30m` waits if another host holds the repository lock.

### rclone from upstream

Debian 13 packages rclone 1.60.1, which is several years old and has open security issues in Debian's tracker. The role installs rclone's official `.deb` instead, pinned to a version and verified against the release's `SHA256SUMS` file before installation. restic comes from Debian.

### Local cache

restic keeps a local metadata cache in `/var/cache/restic`. Without it (systemd services have no `$HOME`), every run downloads the repository index again, which is slower and uses more Google Drive API requests.

### Shared Google client ID (deferred)

rclone warns that its shared Google Drive client ID is being retired during 2026. The first backups also hit the shared client's rate limit, although restic retried and succeeded. Moving to a client ID owned by this homelab is deferred to Phase 10:

- With `drive.file`, a new client cannot see files created by the old one, so the move means creating a new repository.
- The role already supports `restic_backup_rclone_client_id` and `restic_backup_rclone_client_secret`. Setting them is the only change needed.
- Until then, failure alerts make sure a retired client is noticed within a day.

### Tier 2 not yet enabled

Weekly guest images are optional and are not enabled. The decision will be made after a week of Tier 1 usage numbers, weighing Google Drive space against faster recovery.

## Risks

| Risk | Mitigation |
|---|---|
| Google account compromise or lockout | Multi-factor authentication; recovery codes stored offline |
| Backups silently stop working | Failure alerts; weekly integrity checks; periodic restore drills |
| Compromised host deletes backups | Accepted for this homelab's risk level. Every host shares one repository password and token, so this applies to all hosts' backups |
| rclone's shared Google client ID is retired | Failure alerts; move to an own client ID in Phase 10 |
| Storage quota shared with Gmail and Photos | Monitor usage; move to the 100 GB plan if needed |
| Slow restore over the internet | Keep the two most recent guest images on `local` |

## Validation

This decision is complete when a restore drill from Google Drive succeeds and its date and time-to-restore are recorded. Restore drills are repeated every few months.

**Result:** passed on Nov 25, 2026. Vaultwarden was restored and started from the backup in 1:35, the AdGuard Home configuration was restored identical in 0:51, and the `pveLab` configuration was restored on the workstation with only Bitwarden cloud and rclone in 1:53. Details are in [Restore From Backup](../runbooks/restore-from-backup.md#drill-results).
