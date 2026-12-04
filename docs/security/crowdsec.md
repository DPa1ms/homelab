# Intrusion Prevention with CrowdSec

**Applies to:** `apps`
**Phase:** 8, Part 1

## Goal

Detect attacks against the reverse proxy and SSH on `apps` from the logs, and block the attacking address automatically, including on Docker-published ports. Decisions are recorded in [ADR 0003, Decision 7](../decisions/0003-monitoring-and-alerting.md#decision-7-crowdsec-on-apps).

## Setup

| Component | What it does |
|---|---|
| CrowdSec engine | Reads Nginx Proxy Manager's access and error logs and the SSH logs in the systemd journal, and matches them against attack scenarios |
| Firewall bouncer (iptables) | Applies ban decisions to the host firewall, on both the `INPUT` and `DOCKER-USER` chains |
| Notification plugin | Sends each ban to ntfy at high priority |
| CrowdSec Console | Dashboard of alerts and decisions |

Everything is installed by the Ansible `crowdsec` role from CrowdSec's own apt repository. Bans last 4 hours.

## Two Things That Would Have Made It Useless

**1. The default whitelist.** CrowdSec ignores every private address by default. In a lab reached only from the LAN, that would hide every attack. The role removes the default whitelist on every run and replaces it with one that trusts only the admin workstation and `mon`. The addresses come from the Ansible inventory, so none are written in the repository.

`mon` is whitelisted because Kuma's admin-UI check receives a 403 every minute by design, which could otherwise look like probing.

**2. Docker skips the `INPUT` chain.** Traffic to Nginx Proxy Manager's published ports 80 and 443 is forwarded to the container, so a ban only on `INPUT` would block SSH but not the web proxy. The bouncer also uses `DOCKER-USER`, the chain Docker reserves for administrator rules. See [Docker and the Firewall](docker-firewall.md).

## Evidence

A device that is not whitelisted requested about 15 sensitive paths (`.env`, `.git/config`, `backup.sql`, and similar) from the admin hostname, receiving 403 for each.

| Check | Result |
|---|---|
| Ban notification | Arrived on the phone through ntfy |
| HTTPS from the banned device | Timed out, proving the `DOCKER-USER` ban |
| SSH from the banned device | Timed out, proving the `INPUT` ban |
| `cscli decisions list` | Showed the ban; `mon` was not banned and Kuma stayed green |
| `cscli decisions delete --ip <address>` | Removed the ban; access returned |
| Ansible second run | `changed=0` |

## What I Learned

- **Defaults assume an internet-facing server.** Ignoring private addresses makes sense on a public server and is wrong for a LAN lab. Checking what a tool ignores matters as much as what it detects.
- **Docker's firewall behaviour shows up again.** The same forwarding that bypasses UFW also bypasses an `INPUT`-only ban.
- **Monitoring and intrusion prevention can conflict.** A monitor that deliberately triggers 403s looks like an attacker. Whitelisting it is a conscious exception, recorded in the ADR.
- **Whitelisting is a trade-off.** Attacks from the admin workstation are invisible to CrowdSec, so the purple-team exercise uses a separate, non-whitelisted device.

## Related

- [Unblock a Banned Address](../runbooks/crowdsec-unban.md)
- [Applications Host](../hosts/apps.md)
