# ADR 0003: Monitoring, Alerting, and Intrusion Prevention

**Date:** 11/25/26
**Status:** Accepted. Uptime Kuma, ntfy, and CrowdSec implemented Dec 2026 (Phase 8, Part 1); the `siem` checks added in Part 2
**Decision:** Uptime Kuma on a dedicated LXC, with layered checks and alerts through ntfy.sh; CrowdSec on `apps` with a host firewall bouncer

## Context

After Phase 7, backups report to healthchecks.io, but nothing watches whether hosts and services are up. An outage is only noticed when someone tries to use the service.

The requirements are:

- Know when a host or a service goes down, and which one to look at first.
- The monitor must not go down together with what it monitors, and something must notice when the monitor itself fails.
- Alerts must reach a phone even when the whole lab is down.
- Monitoring must add as little network access as possible to the hardened hosts.

## Decision 1: Uptime Kuma on Its Own LXC

Uptime Kuma runs on a new unprivileged LXC, `mon` (1 vCPU, 512 MB RAM, 4 GB disk), which runs nothing else.

### Reasons

- A monitor on `apps` could not report `apps` being down.
- Keeping it separate from the Wazuh VM (`siem`) means each can see the other fail.
- An LXC is enough for a single lightweight service and uses fewer resources than a VM.

### Alternatives Considered

- **On `apps`:** shares its fate with the services it watches.
- **On `siem`:** a Wazuh outage would also take down monitoring.

## Decision 2: Docker Inside the LXC

Kuma runs from a pinned Docker image, deployed with the existing `docker` and `compose_stack` roles from `hosts/mon/compose/uptime-kuma/docker-compose.yml`. The container has `nesting=1` and `keyctl=1` set in Proxmox, which Docker needs inside an unprivileged LXC.

### Reasons

- Same deployment, update, and backup pattern as every other application. No new role.
- The Proxmox firewall filters traffic on the host side of the container's interface, so Docker inside the container cannot bypass it. This avoids the Docker and UFW problem the VMs have (see [Docker and the Firewall](../security/docker-firewall.md)).

### Alternatives Considered

- **Native Node.js install:** needs a new role, a build step, and an update process used nowhere else.
- **A full VM:** more resources than one service needs.

## Decision 3: Layered Checks

Kuma checks each host and, separately, the services on it. Which alerts fire together shows where a problem is.

| Layer | Check | Type |
|---|---|---|
| Host | `pveLab`, `dns`, `apps`, `vault`, `siem` | Ping |
| Service | AdGuard Home resolves a known name | DNS |
| Service | Actual Budget at `budget.lab` | HTTPS |
| Service | Nginx Proxy Manager at `npm.lab`, expecting **403** | HTTPS |
| Service | Vaultwarden at `https://vault.<tailnet>.ts.net/alive`, over Tailscale | HTTPS |
| Service | Wazuh dashboard at `wazuh.lab`, expecting **403** | HTTPS |
| Service | Wazuh agent listener on `siem`, port 1514 | TCP |
| Service | Proxmox web UI on port 8006 (certificate not checked, because `pveLab` uses a self-signed certificate) | HTTPS |

The `npm.lab` and `wazuh.lab` checks expect 403 because `mon` is not on the admin access list. A 403 proves both that NPM is running and that the access list is still enforced; a 200 would mean the restriction broke. HTTPS checks also warn before certificates expire.

### Reading the Alerts

| Alerts | Where to start |
|---|---|
| A host's ping and all its services | The guest itself: Proxmox console, state, resources |
| Services only, the host still pings | The application: containers, logs, NPM |
| The DNS check and every `*.lab` check | AdGuard Home. Name-based checks fail when DNS does |
| Everything, including `pveLab` | The Proxmox host or the network |
| healthchecks.io reports `mon` silent | `mon` itself |

### Noise Control

- Each check retries 2–3 times before alerting.
- Two recurring maintenance windows pause only the service checks whose containers a nightly backup stops:

    | Window | Schedule | Paused checks |
    |---|---|---|
    | `apps` backup | 02:19–02:34 daily (cron `19 2 * * *`, 15 minutes) | Actual Budget, Nginx Proxy Manager admin |
    | `vault` backup | 02:39–02:54 daily (cron `39 2 * * *`, 15 minutes) | Vaultwarden |

    Each backup is scheduled one minute after its window opens, may start up to 5 minutes late (the timer's random delay) plus about a minute of timer accuracy, and takes about a minute. 15 minutes leaves plenty of headroom. One window per host keeps every other check active, instead of pausing all three services for 45 minutes. Ping checks are never paused, because the guests stay up during backups, and `mon`'s own backup needs no window because it stops only Kuma.
- Checks are grouped by host on the dashboard.

### Alternatives Considered

- **Monitoring Docker containers directly:** requires mounting the Docker socket, which gives root on the host. Rejected; the HTTPS checks cover the same services.

## Decision 4: Alerts Through ntfy.sh

Kuma and healthchecks.io both send alerts to the hosted ntfy.sh service, so all alerts arrive in one phone app.

- The hosted service is used, not a self-hosted ntfy, because alerts must leave the lab when the lab is down.
- On ntfy.sh, anyone who knows a topic name can read and post to it, so the topic is a long random string stored in Bitwarden and treated as a secret.

### Watching the Watcher

- `mon` pings its own healthchecks.io check every few minutes. If the pings stop, healthchecks.io alerts through ntfy.
- `mon` gets a Wazuh agent like every other host.

## Decision 5: Network Access for `mon`

Each new path is the narrowest one that lets a check work.

| Path | Purpose | Control |
|---|---|---|
| `mon` → each guest, ICMP | Host checks | Proxmox firewall rule per guest. UFW on the VMs already allows ping |
| `mon` → `pveLab` 8006/tcp | Proxmox UI check | Datacenter firewall rule for `mon` only. SSH stays limited to the admin workstation |
| `mon` → `vault` 443 over Tailscale | Vaultwarden check | `mon` joins the tailnet as `tag:monitor`; the access policy allows only `tag:monitor` → `tag:server:443` |
| `mon` → `dns` 53, `apps` 443 | DNS and `*.lab` checks | Already open to the LAN |

### Vaultwarden: Why Tailscale

The Vaultwarden check goes through Tailscale, the same path the phone uses: Tailscale, `tailscale serve`, Tailscale's certificate, and Vaultwarden. Any broken link shows up before it locks anyone out.

The alternative was a timer on `vault` that checks `127.0.0.1:8080/alive` locally and reports to a Kuma push monitor. It needs no tailnet changes, but it would stay green while Tailscale or `serve` were broken.

A dedicated `tag:monitor` keeps the rule narrow. Reusing `tag:server` would have let servers reach each other.

## Decision 6: Access to Kuma

- Day to day: `kuma.lab` through Nginx Proxy Manager, with the `admin-only` access list and the wildcard certificate.
- Fallback when `apps` is down: `mon:3001` directly, allowed only from the admin workstation by the Proxmox firewall.
- The Kuma account uses a strong password and two-factor authentication.

## Decision 7: CrowdSec on `apps`

CrowdSec reads Nginx Proxy Manager's logs and the SSH logs on `apps`, and bans attacking addresses on the host firewall.

| Choice | Decision | Alternative rejected |
|---|---|---|
| Enforcement | Keep the official Nginx Proxy Manager image. CrowdSec's iptables firewall bouncer blocks banned addresses on both the `INPUT` and `DOCKER-USER` chains | NPMplus, a fork with a built-in bouncer and web application firewall. Migration is one-way, and it replaces a working proxy with a fork under a different licence and maintainer |
| Why `DOCKER-USER` | Traffic to Docker-published ports (80 and 443) skips the `INPUT` chain, so a ban only on `INPUT` would not stop requests to Nginx Proxy Manager. This is the same Docker behaviour described in [Docker and the Firewall](../security/docker-firewall.md) | — |
| Whitelist | CrowdSec's default parser ignores every private address, which would hide every attack in a LAN-only lab. It is removed and replaced with a whitelist of only the admin workstation and `mon` | Keeping the default whitelist |
| Why whitelist `mon` | Kuma's `npm.lab` check receives a 403 every minute by design, which could look like probing | — |
| Installation | Native packages from CrowdSec's own apt repository, through an Ansible `crowdsec` role. Debian's own package is older | Running CrowdSec in containers. The firewall bouncer has to run on the host anyway |
| Scope | `apps` only, where Nginx Proxy Manager runs. fail2ban stays on every host; on `apps` both watch SSH, which is harmless | CrowdSec on every host |
| Notifications | Each ban is sent to the same ntfy topic at high priority | — |
| CrowdSec Console | Enrolled for its dashboard, used for screenshots in the write-ups. Enrolment is a one-time manual step | — |

Bans last 4 hours. The whitelist and ntfy topic come from the inventory and Ansible Vault, so no addresses or secrets are stored in the role.

## Backups

Kuma's data (its SQLite database, monitors, and settings) is backed up daily by the `restic_backup` role, with the stack stopped during the backup like the other applications. `mon` gets its own healthchecks.io check for the backup, alongside the heartbeat check.

## Risks

| Risk | Mitigation |
|---|---|
| ntfy.sh outage or change | Email alerts from healthchecks.io remain as a second channel |
| ntfy topic leaks | Random topic stored as a secret; change the topic in Kuma, healthchecks.io, and the phone app |
| `mon` compromised | It can reach only the Vaultwarden login page over Tailscale (still protected by the master password and TOTP), the Proxmox UI login, and services already open to the LAN |
| DNS outage produces many alerts at once | The DNS check identifies the cause; see [Reading the Alerts](#reading-the-alerts) |
| Alert fatigue | Retries, the backup maintenance window, and only alerting on states that need action |
| Ping blocked inside the container | Tested when `mon` was built: works |
| CrowdSec bans a trusted device | The admin workstation and `mon` are whitelisted; `sudo cscli decisions delete --ip <address>` removes a ban |
| Attacks from whitelisted addresses go unseen | Accepted: the admin workstation is trusted. The purple-team exercise uses a separate, non-whitelisted device |
| A CrowdSec hub update reinstalls the default private-network whitelist | Ansible removes it again on every run |

## Validation

This decision is complete when:

- Shutting down a guest produces its host alert and its service alerts, and starting it again clears them.
- Stopping one container produces only that service's alert.
- Temporarily adding `mon` to the `admin-only` access list makes the `npm.lab` check fail, proving the 403 check works.
- Alerts from both Kuma and healthchecks.io arrive through ntfy.
- Stopping `mon` makes healthchecks.io alert.
- No alerts fire during a normal night of backups.
- A probe of `budget.lab` from a non-whitelisted device produces a CrowdSec ban, an ntfy alert, and a timeout for that device on ports 80 and 443 until the ban is removed.
