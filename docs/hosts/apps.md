# Apps

**Status:** Planned
**Built in:** Phase 5

## Purpose

Hosts general-purpose Docker applications behind Nginx Proxy Manager, starting with Actual Budget. Nginx Proxy Manager serves HTTPS with a wildcard certificate obtained through a Cloudflare DNS-01 challenge, so no ports are opened to the internet. Applications run on their own VM, separate from DNS and from password storage.

## Specifications

| Property | Value |
|---|---|
| Type | VM (cloned from `tmpl-debian`) |
| OS | Debian 13 |
| vCPU | 4 |
| RAM | 8 GB |
| Disk | 32 GB |
| Start at boot / order | Yes / 2 |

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
