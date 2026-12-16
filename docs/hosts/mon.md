# mon

**Status:** Built
**Built in:** Phase 8

## Purpose

Runs Uptime Kuma, which watches every other host and service and sends alerts to a phone through ntfy. It runs on its own small container so it never goes down together with the services it monitors. The design is recorded in [ADR 0003](../decisions/0003-monitoring-and-alerting.md).

## Specifications

| Property | Value |
|---|---|
| Type | Unprivileged LXC, `nesting=1,keyctl=1`, `/dev/net/tun` passed through |
| OS | Debian 13 (Proxmox LXC template) |
| vCPU | 1 |
| RAM | 512 MB, 512 MB swap |
| Disk | 4 GB on `local-lvm` |
| Network | Static IPv4 in the lab range on `vmbr0` (`/16`), container firewall enabled on `net0`; Tailscale (`tag:monitor`) |
| Container DNS | `dns` (AdGuard Home), so Kuma can resolve `*.lab` names |
| Start at boot / order | Yes / 5, after every host it monitors |

`nesting` and `keyctl` let Docker run inside the unprivileged container. `/dev/net/tun` lets Tailscale create its network interface.

## Services

| Service | Port | Exposed to | Notes |
|---|---|---|---|
| Uptime Kuma | 3001 TCP | Admin IP set and `apps` | Reached through `https://kuma.lab.<domain>` (admin access list), or directly as a fallback when `apps` is down |
| Tailscale | — | Tailnet | Outbound only; used to check Vaultwarden the same way phones reach it |
| SSH | 22 TCP | Admin IP set only | Key-only, `dpa1ms` only |

## Firewall Rules

The Proxmox container firewall protects this host, because UFW does not run in unprivileged containers. The input policy is `DROP`; outbound traffic is allowed so Kuma can run its checks and send alerts.

| Direction | Port / protocol | Source | Reason |
|---|---|---|---|
| IN | 22 TCP | `admin` IP set | Administrative SSH |
| IN | 3001 TCP | `admin` IP set | Direct access to Kuma (fallback) |
| IN | 3001 TCP | `apps` | Nginx Proxy Manager serves `kuma.lab` |
| IN | Ping macro | `lan` IP set | Reachability checks |

`mon` runs a Wazuh agent like every other host. Its file integrity monitoring is real-time rather than who-data, because `auditd` cannot run in an LXC. See [Security Monitoring with Wazuh](../security/wazuh.md).

`mon` is also the only member of the `monitor` IP set, which other firewalls use to let it in:

| Where | Rule | Reason |
|---|---|---|
| Datacenter firewall | IN 8006 TCP from `monitor` | Proxmox web UI check. SSH to `pveLab` stays limited to the admin workstation |
| `apps`, `vault`, `dns` | Ping from `lan` (already present) | Host checks |
| Tailscale access policy | `tag:monitor` → `tag:server:443` only | Vaultwarden check |
| `siem` | 1514 TCP from the `agents` IP set, which includes `mon` | Agent connection, and Kuma's TCP check |

Because Kuma runs in Docker inside an LXC, the Proxmox firewall filters its traffic outside the container, and Docker cannot bypass it. See [Docker and the Firewall](../security/docker-firewall.md#containers-inside-an-lxc).

## Configuration

### Installation

1. **Container:** created with `pct create` from the Debian 13 template, with the specifications above, then `pct set <id> --dev0 /dev/net/tun`.
2. **Administrative user:** created from `pveLab` with `pct exec`, the same way as `dns`. See [Baseline Hardening](../security/baseline-hardening.md#vms-and-lxc-containers).
3. **Ansible:** `ansible-playbook playbooks/site.yml --limit mon` applies `common`, `docker`, `tailscale` (joining as `tag:monitor`), `compose_stack` (Kuma), `heartbeat`, and `restic_backup`. A second run makes no changes.

| Stack | Image | Data on the host |
|---|---|---|
| `uptime-kuma` | `louislam/uptime-kuma:2.5.11-slim` | `/opt/stacks/uptime-kuma/data` (SQLite) |

The slim image leaves out Chromium and the embedded MariaDB, which this setup does not use.

### Monitors

Every check retries twice before alerting, and checks are grouped by host. The full design, including how to read which alerts fire together, is in [ADR 0003](../decisions/0003-monitoring-and-alerting.md#decision-3-layered-checks).

| Group | Check | Type |
|---|---|---|
| pveLab | Host ping; Proxmox web UI (certificate not checked, self-signed) | Ping, HTTPS |
| dns | Host ping; AdGuard resolves `budget.lab` | Ping, DNS |
| apps | Host ping; Actual Budget; Nginx Proxy Manager admin, **expecting 403** | Ping, HTTPS |
| vault | Host ping; Vaultwarden `/alive` over Tailscale | Ping, HTTPS |
| siem | Host ping; Wazuh dashboard at `wazuh.lab`, **expecting 403**; agent listener on port 1514 | Ping, HTTPS, TCP |

Two recurring maintenance windows pause only the checks whose containers a nightly backup stops: 02:19–02:34 for Actual Budget and the Nginx Proxy Manager admin check, and 02:39–02:54 for Vaultwarden. Ping checks are never paused. See [ADR 0003](../decisions/0003-monitoring-and-alerting.md#noise-control).

### Alerts

| Source | Channel | Priority |
|---|---|---|
| Uptime Kuma | ntfy | High for down, low for up |
| healthchecks.io (backups and the `mon` heartbeat) | ntfy and email | High for down, low for up |

### Heartbeat

The `heartbeat` role installs a timer that runs every 5 minutes. If Kuma answers on `127.0.0.1:3001`, it pings healthchecks.io; if Kuma still has not answered after about two minutes of retries, it sends a failure ping so the alert is immediate. It skips runs while `mon`'s own backup is running (the backup is a oneshot service, so `activating` counts as running), and the retries cover the minute or so Kuma takes to start again after the backup. If `mon` stops entirely, the pings stop and healthchecks.io alerts after its grace time.

### Kuma Hardening

- Admin account created immediately after deployment (Kuma grants admin to the first visitor), with two-factor authentication.
- **Trust Proxy** enabled, so Kuma logs the real client address behind Nginx Proxy Manager.
- The `kuma.lab` proxy host has **Websockets Support**, which Kuma's interface needs, and the `admin-only` access list.

## Backup

| Tier | What | Schedule |
|---|---|---|
| Tier 1 | `/opt/stacks/uptime-kuma` (monitors, settings, history) | Daily at 02:50 |
| Tier 2 | Full container backup | Not enabled (optional) |

Kuma stops for a few seconds during its backup. Backups are configured by the `restic_backup` role from `ansible/inventory/host_vars/mon/backup.yml`. See [ADR 0002](../decisions/0002-backup-strategy.md).

## Restore

1. Recreate the container and administrative user as described under [Installation](#installation).
2. Generate a new one-time Tailscale key tagged `tag:monitor`, encrypt it into `host_vars/mon/secrets.yml`, and run `ansible-playbook playbooks/site.yml --limit mon`.
3. Stop the stack, restore `/opt/stacks/uptime-kuma/data` from the latest backup, and start it again. See [Restore From Backup](../runbooks/restore-from-backup.md).

**Last tested:** Not yet drilled.

## Verification

| Check | Result |
|---|---|
| Ansible second run | `changed=0` |
| Ping from inside the Kuma container | Works |
| `vault` shut down | Alerts for the `vault` ping and Vaultwarden; both recovered when started |
| Actual Budget container stopped | Only the Actual Budget check alerted; the `apps` ping stayed up |
| `mon` temporarily added to the `admin-only` access list | The `npm.lab` check failed (200 instead of 403), proving the check works |
| Kuma container stopped | healthchecks.io alerted through ntfy within 5 minutes |
| `https://kuma.lab.<domain>` from a non-admin device | `403 Forbidden` |
| Night of backups (Dec 2026) | Each maintenance window was active only during its own 15 minutes; no alerts |

## Known Issues

- **Maintenance window effective date range.** When a maintenance window was created, Kuma filled in an effective date range of a single day, so the recurring window expired and never ran. Nothing reports this: the window looks configured. Fixed by leaving the date range open-ended. Check this field whenever a window is created or edited.

- **`/dev/net/tun` and the Vaultwarden check.** Both first failed because of typos (the container ID and the tailnet name), not configuration problems. Worth checking first if either fails after a rebuild.
- **False heartbeat alert during the backup (Dec 5, 2026).** A heartbeat run at 02:55:32 landed while `mon`'s backup had Kuma stopped, and sent a failure ping instead of skipping. The skip used `systemctl is-active`, but the backup is a `Type=oneshot` service, which reports `activating` rather than `active` for its whole run, so the check never matched. Earlier nights passed only because no heartbeat happened to fall inside the one-minute backup. Fixed by treating both `active` and `activating` as running. The local check also now retries for about two minutes, so a run straight after the backup, while Kuma is still starting, does not alert either. healthchecks.io has no scheduled maintenance windows (only manual pause and resume through its API), so the fix belongs in the script.
- **Proxmox UI check without certificate validation.** Accepted: `pveLab` uses a self-signed certificate, and the check only needs to know the UI answers.
