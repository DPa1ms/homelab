# ADR 0002: Backup Strategy

**Date:** 11/19/26
**Status:** Accepted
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

- rclone uses its built-in client ID and the `drive.file` scope, so it can only access files it created.
- A custom client ID must not be left in Google's "Testing" mode, because its token expires after 7 days and would silently stop unattended backups.
- `--drive-use-trash=false` is passed to rclone so pruned data frees storage instead of filling the trash.
- Retention: `restic forget --keep-daily 7 --keep-weekly 4 --prune`.
- Integrity: `restic check --read-data-subset=5%` runs weekly.
- Backups run from systemd timers deployed by an Ansible `backup` role.
- Each backup job reports failures through ntfy or healthchecks.io.

### Alternatives Considered

- **rclone sync with rclone crypt:** Not selected because encryption, retention, and error handling would all need custom scripts.

## Decision 4: Credential Protection

- The restic repository password is stored in Bitwarden cloud and on paper, never only in Vaultwarden, so Vaultwarden can be restored even when it is unavailable.
- `rclone.conf` and restic password files are readable only by root and are excluded from Git.
- The Google account uses multi-factor authentication.

## Risks

| Risk | Mitigation |
|---|---|
| Google account compromise or lockout | Multi-factor authentication; recovery codes stored offline |
| Backups silently stop working | Failure alerts; weekly integrity checks; periodic restore drills |
| Compromised host deletes backups | Accepted for this homelab's risk level; Google Drive trash and version history offer limited recovery |
| Storage quota shared with Gmail and Photos | Monitor usage; move to the 100 GB plan if needed |
| Slow restore over the internet | Keep the two most recent guest images on `local` |

## Validation

This decision is complete when a restore drill from Google Drive succeeds and its date and time-to-restore are recorded. Restore drills are repeated every few months.
