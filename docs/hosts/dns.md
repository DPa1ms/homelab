# dns

**Status:** Planned
**Built in:** Phase 4

## Purpose

AdGuard Home provides DNS resolution and ad and tracker filtering for the whole LAN. It also holds the wildcard rewrite that points every internal `*.lab` name at the apps host. It runs in its own small container so DNS stays up while other hosts are rebooted or rebuilt.

## Specifications

| Property | Value |
|---|---|
| Type | Unprivileged LXC |
| OS | Debian 13 (Proxmox LXC template) |
| vCPU | 1 |
| RAM | 512 MB |
| Disk | 4 GB |
| Start at boot / order | Yes / 1 |

## Services

| Service | Port | Exposed to | Notes |
|---|---|---|---|

## Firewall Rules

| Direction | Port / protocol | Source | Reason |
|---|---|---|---|

## Configuration

Where the config lives in this repo (`hosts/<host>/`) and on the host.

## Backup

What is backed up (Tier 1 / Tier 2), schedule, and retention. See [ADR 0002](../decisions/0002-backup-strategy.md).

## Restore

Step-by-step restore procedure, with the date it was last tested.

## Known Issues

- None yet.
