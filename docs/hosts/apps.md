# Apps

**Status:** Built
**Built in:** Phase 5

## Purpose

Hosts general-purpose Docker applications behind Nginx Proxy Manager, starting with Actual Budget. Nginx Proxy Manager serves HTTPS with a wildcard certificate obtained through a Cloudflare DNS-01 challenge, so no ports are opened to the internet. Applications run on their own VM, separate from DNS and from password storage.

## Specifications

| Property | Value |
|---|---|
| VMID | 202 |
| Type | VM (full clone of `tmpl-debian`) |
| OS | Debian 13 |
| vCPU | 4 |
| RAM | 8 GB |
| Disk | 32 GB |
| Network | Static IPv4 on `vmbr0` (`/16`), Proxmox firewall enabled on `net0` |
| DNS | `dns` (AdGuard Home), so `*.lab` names resolve on the host |
| Start at boot / order | Yes / 2 |

## Services

| Service | Port | Exposed to | Notes |
|---|---|---|---|
| Nginx Proxy Manager (HTTPS) | 443 TCP | LAN | Serves every application under the `*.lab` wildcard certificate |
| Nginx Proxy Manager (HTTP) | 80 TCP | LAN | Redirects to HTTPS |
| Nginx Proxy Manager admin UI | 81 TCP | Localhost only | Reached through `https://npm.lab.<domain>` (admin access list) or an SSH tunnel |
| Actual Budget | 5006 TCP | `proxy` Docker network only | Not published; reached through `https://budget.lab.<domain>` |
| SSH | 22 TCP | Admin IP set only | Key-only, `dpa1ms` only |

| Hostname | Destination | Access |
|---|---|---|
| `budget.lab.<domain>` | `actual:5006` | LAN |
| `npm.lab.<domain>` | `127.0.0.1:81` (NPM admin UI) | Admin workstation only, through an NPM access list |

## Firewall Rules

This host has two firewall layers. Docker writes its own iptables rules for published ports, which bypass UFW inside the VM, so the Proxmox firewall at the bridge is the layer that restricts container traffic. See [Docker and the Firewall](../security/docker-firewall.md).

**Proxmox VM firewall** (outside the VM, input policy `DROP`):

| Direction | Port / protocol | Source | Reason |
|---|---|---|---|
| IN | HTTPS macro (443 TCP) | `lan` IP set | Applications over HTTPS |
| IN | HTTP macro (80 TCP) | `lan` IP set | Redirect to HTTPS |
| IN | Ping macro | `lan` IP set | Reachability checks |
| IN | 22 TCP | `admin` IP set | Administrative SSH |

**UFW** (inside the VM, from the `common` role): deny incoming, allow SSH from the management address.

## Configuration

### Deployment

1. **VM:** full clone of `tmpl-debian` (see [VM Template](../proxmox/vm-template.md)), with `firewall=1` set on `net0` before first boot.
2. **Ansible:** `ansible-playbook playbooks/site.yml --limit apps` applies the `common` and `docker` roles, then the `compose_stack` role. A second run makes no changes.

The `compose_stack` role creates `/opt/stacks/<stack>/` for each stack, copies that stack's compose file from `hosts/apps/compose/<stack>/` in this repository, and starts it with Docker Compose. Stacks are deployed in order, because Nginx Proxy Manager creates the shared network that Actual Budget joins.

| Stack | Image | Data on the host |
|---|---|---|
| `npm` | `jc21/nginx-proxy-manager:2.15.1` | `/opt/stacks/npm/data`, `/opt/stacks/npm/letsencrypt` |
| `actual` | `actualbudget/actual-server:26.11.0` | `/opt/stacks/actual/data` |

Image tags are pinned rather than `latest`, so updates happen deliberately. See the application update procedure in [Runbooks](../runbooks/README.md).

### Network Design

Nginx Proxy Manager is the only container that publishes ports. Application containers join a shared Docker network, `proxy`, and Nginx Proxy Manager reaches them by container name. Applications therefore have no listening ports on the host at all.

### Certificate

A single Let's Encrypt wildcard certificate covers `*.lab.<domain>`. It is issued with a DNS-01 challenge through Cloudflare, so no public DNS records or open ports are needed. The Cloudflare API token is limited to `Zone:DNS:Edit` on one zone, and is entered only in the Nginx Proxy Manager web UI. Renewal is automatic; see [Certificate Renewal](../runbooks/certificate-renewal.md).

### Nginx Proxy Manager Hardening

- The admin UI listens only on localhost. It is reached through an HTTPS proxy host restricted by an access list to the admin workstation, so the login never crosses the network in plain HTTP. Other devices receive `403 Forbidden`.
- Two-factor authentication is enabled on the admin account.
- Proxy hosts use **Force SSL**, **HTTP/2**, **HSTS**, and **Block common exploits**.

### Actual Budget

Actual Budget requires HTTPS in the browser, which Nginx Proxy Manager provides. The Phase 7 backup gate passed on Nov 25, 2026, so real budget data can now be stored.

## Backup

| Tier | What | Schedule |
|---|---|---|
| Tier 1 | `/opt/stacks/actual` (budget data and compose files) | Daily at 02:20 |
| Tier 1 | `/opt/stacks/npm`, except `data/logs` (proxy hosts, access lists, certificates, Cloudflare credentials) | Daily at 02:20 |
| Tier 2 | Full VM backup | Not enabled (optional) |

Both stacks are stopped during the backup so their SQLite databases are copied in a consistent state, which makes the sites unavailable for about a minute. The Nginx Proxy Manager data includes the Cloudflare API token, so backups must stay encrypted. Backups are configured by the `restic_backup` role from `ansible/inventory/host_vars/apps/backup.yml`. See [ADR 0002](../decisions/0002-backup-strategy.md).

## Restore

To rebuild from scratch:

1. Clone `tmpl-debian` and configure the VM as described under [Deployment](#deployment).
2. Run `ansible-playbook playbooks/site.yml --limit apps`.
3. Stop both stacks, restore `/opt/stacks/npm/` and `/opt/stacks/actual/` data directories from the latest backup, and start the stacks again. See [Restore From Backup](../runbooks/restore-from-backup.md).
4. Verify that `https://budget.lab.<domain>` loads with a valid certificate.

**Last tested:** Backups run daily; a full restore of `apps` has not been drilled yet. The Phase 7 drill covered `vault`, `dns`, and `pveLab`.

## Verification

| Check | Result |
|---|---|
| Ansible second run | `changed=0` |
| `https://budget.lab.<domain>` | `HTTP/2 200` with a valid Let's Encrypt wildcard certificate |
| Listening ports on the host | 80 and 443 on all interfaces; 81 on `127.0.0.1` only; 5006 not published |
| `https://budget.lab.<domain>` from a non-admin device | Loads |
| `https://npm.lab.<domain>` from a non-admin device | `403 Forbidden` |
| `nmap -Pn -p 22,80,81,443,5006` from a non-admin device | 80 and 443 open; 22, 81, and 5006 filtered |

## Known Issues

- **Docker bypasses UFW.** Published container ports are handled by Docker's own iptables rules before UFW sees the traffic. Mitigated by publishing only Nginx Proxy Manager's 80 and 443, binding the admin UI to localhost, and filtering at the Proxmox firewall. See [Docker and the Firewall](../security/docker-firewall.md).
