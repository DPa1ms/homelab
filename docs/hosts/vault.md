# vault

**Status:** Planned
**Built in:** Phase 6

## Purpose

Runs Vaultwarden for self-hosted password management. It is isolated on its own VM with no LAN or internet exposure: Vaultwarden listens on localhost only, and Tailscale is the only way in, with HTTPS from Tailscale's own certificates.

## Specifications

| Property | Value |
|---|---|
| Type | VM (cloned from `tmpl-debian`) |
| OS | Debian 13 |
| vCPU | 2 |
| RAM | 2 GB |
| Disk | 16 GB |
| Start at boot / order | Yes / 3 |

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
