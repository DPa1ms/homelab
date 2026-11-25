# dns

**Status:** Built
**Built in:** Phase 4

## Purpose

AdGuard Home provides DNS resolution and ad and tracker filtering for the whole LAN. It also holds the wildcard rewrite that points every internal `*.lab` name at the apps host. It runs in its own small container so DNS stays up while other hosts are rebooted or rebuilt.

## Specifications

| Property | Value |
|---|---|
| VMID | 201 |
| Type | Unprivileged LXC, `nesting=1` |
| OS | Debian 13 (Proxmox LXC template) |
| vCPU | 1 |
| RAM | 512 MB, 512 MB swap |
| Disk | 4 GB on `local-lvm` |
| Network | Static IPv4 on `vmbr0` (`/16`), container firewall enabled on `net0` |
| Container DNS | The router, not itself, so the container can still reach the internet if AdGuard Home fails |
| Start at boot / order | Yes / 1 |

## Services

| Service | Port | Exposed to | Notes |
|---|---|---|---|
| AdGuard Home DNS | 53 TCP/UDP | LAN | Plain DNS for every client on the LAN |
| AdGuard Home web UI | 80 TCP | Admin IP set only | Can also be reached through an SSH tunnel: `ssh -L 8080:127.0.0.1:80 dpa1ms@<dns-ip>` |
| SSH | 22 TCP | Admin IP set only | Key-only, `dpa1ms` only |

## Firewall Rules

The Proxmox container firewall protects this host, because UFW does not run in unprivileged containers. The input policy is `DROP`; outbound traffic is allowed so AdGuard Home can reach its upstream servers.

| Direction | Port / protocol | Source | Reason |
|---|---|---|---|
| IN | DNS macro (53 TCP/UDP) | `lan` IP set | DNS for the LAN |
| IN | Ping macro | `lan` IP set | Reachability checks |
| IN | 22 TCP | `admin` IP set | Administrative SSH |
| IN | 80 TCP | `admin` IP set | AdGuard Home web UI |

A port scan from a non-admin LAN device shows 53 open and 22 and 80 filtered.

## Configuration

### Installation

The host is built in three steps:

1. **Container:** created with `pct create` from the Debian 13 template, with the specifications above.
2. **Administrative user:** created from pveLab with `pct exec`, because LXC containers have no cloud-init. See [Baseline Hardening](../security/baseline-hardening.md#vms-and-lxc-containers).
3. **Ansible:** `ansible-playbook playbooks/site.yml --limit dns` applies the `common` role and the `adguard_home` role. A second run makes no changes.

The `adguard_home` role installs a pinned AdGuard Home release (`v0.107.79`). It verifies the download against the release's published `checksums.txt` before unpacking it to `/opt/AdGuardHome`, and installs it as the `AdGuardHome` systemd service. This replaces piping an install script into a shell, so the installed version is known and verified.

### AdGuard Home Settings

| Setting | Value | Reason |
|---|---|---|
| Upstream DNS | DNS-over-HTTPS to Quad9 (`dns.quad9.net`) and Cloudflare | Queries leave the network encrypted. Both upstreams validate DNSSEC, and Quad9 also blocks known malware domains. |
| Upstream mode | Load-balancing | Spreads queries across both providers, so neither sees every lookup |
| Bootstrap DNS | `9.9.9.9`, `1.1.1.1` | Used only to resolve the DNS-over-HTTPS server names |
| Private reverse DNS | The router | Resolves local addresses in the query log |
| DNSSEC | Enabled | Rejects forged DNS answers. AdGuard Home relies on its upstreams to validate signatures, so every upstream must be a validating resolver. |
| Blocklist | HaGeZi Multi Pro | One balanced list, recommended by its author for most users. A single list avoids duplicate entries and makes false positives easy to trace. If it blocks too much, the fallback is HaGeZi Normal. |
| DNS rewrite | `*.lab.<domain>` → the apps VM | New services need no DNS change |
| Rate limit | 20 queries per second per device (`ratelimit_subnet_len_ipv4: 32`); the router is exempt | Rate limiting defends against DNS amplification. The default groups clients by `/24`, which on a `/16` LAN would make many devices share one limit. The router is exempt because it forwards queries for every device while its DNS proxy is on. |
| Query log and statistics retention | 7 days | The query log records every site every device visits, so short retention protects privacy and the 4 GB disk |

### Files

| Location | Contents |
|---|---|
| `/opt/AdGuardHome/AdGuardHome.yaml` (on the host) | Live configuration, including the admin password hash |
| `hosts/dns/AdGuardHome.yaml.example` (repo) | Sanitized copy with placeholders for the password hash, domain, IPs, and client names |
| `ansible/roles/adguard_home/` (repo) | Installation role |

### Network Integration

The router's DHCP hands out `dns` as the only DNS server. A public secondary server is deliberately not configured, because clients would use it at random and bypass filtering. pveLab resolves through the router rather than through `dns`, so the hypervisor never depends on a guest it hosts.

## Backup

| Tier | What | Schedule |
|---|---|---|
| Tier 1 | `/opt/AdGuardHome/AdGuardHome.yaml` (settings, rewrites, blocklist selection) | Daily at 02:00 |
| Tier 2 | Full container backup | Not enabled (optional) |

The query log and statistics are not backed up. Backups are configured by the `restic_backup` role from `ansible/inventory/host_vars/dns/backup.yml`. See [ADR 0002](../decisions/0002-backup-strategy.md).

## Restore

To rebuild from scratch:

1. Recreate the container and administrative user as described under [Installation](#installation).
2. Run `ansible-playbook playbooks/site.yml --limit dns`.
3. Stop AdGuard Home, restore `AdGuardHome.yaml` from the latest backup to `/opt/AdGuardHome/`, and start it again. See [Restore From Backup](../runbooks/restore-from-backup.md).
4. Verify with the checks in [DNS Is Down](../runbooks/dns-down.md#verification).

**Last tested:** Nov 25, 2026. `AdGuardHome.yaml` restored identical to the live file in 0:51.

To restore service quickly during an outage, move the router's DNS back to its default; see [DNS Is Down](../runbooks/dns-down.md).

## Known Issues

- **Router DNS proxy hides client addresses.** With some eero features enabled (local DNS caching, eero Plus or eero Secure filtering, HomeKit, internet backup), the eero hands out its own address as the DNS server and forwards queries to AdGuard Home. Filtering still works, but every query appears to come from the eero. Turning those features off lets clients query AdGuard Home directly. Client names must be added manually in AdGuard Home's client settings, because the eero does not provide them.
- **Container firewall needs `firewall=1` on the network device.** The rules were defined but not enforced until the Firewall option was enabled on `net0`. Found with a port scan from a non-admin device.
- **Non-validating upstream.** The first configuration used Quad9's unfiltered endpoint (`dns10.quad9.net`), which neither validates DNSSEC nor blocks malware. With load-balancing, about half of all queries skipped validation, even though a single DNSSEC test passed. Found by reviewing the configuration file and fixed by switching to `dns.quad9.net`.
- **Rate limit grouping.** The default rate limit applies per `/24`, and the router's DNS proxy made every query appear to come from one address. Busy periods could have dropped queries for the whole LAN. Fixed by limiting per device and exempting the router.
- **Source port versus destination port.** The web UI rule was first created with a source port of 80 instead of a destination port, so it never matched and the web UI was blocked. The Proxmox firewall log showed the dropped packets with `DPT=80`, which identified the mistake.
