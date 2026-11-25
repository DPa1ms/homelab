# Homelab Architecture

## 1. Overview

The homelab is built around an HP EliteDesk 800 G6 Mini running Proxmox VE.

The environment is designed to provide a self-hosted infrastructure platform for virtualization, networking, automation, security, and application hosting.

Services are separated into dedicated virtual machines and containers to improve isolation, simplify maintenance, and make backups and recovery more manageable.

## 2. Physical Hardware

### Hypervisor

| Component | Specification |
|---|---|
| Manufacturer | HP |
| Model | EliteDesk 800 G6 Mini |
| Hostname | pveLab |
| Hypervisor | Proxmox VE |
| CPU | Intel Core i7-10700 |
| CPU Cores | 8 cores / 16 threads |
| Memory | 32 GB RAM |

### Primary Storage

| Component | Specification |
|---|---|
| Manufacturer | Western Digital |
| Model | PC SN730 SDBPNTY-512G-1006 |
| Interface | M.2 NVMe |
| Capacity | 512 GB |

### Backup Storage

Backups are stored off-site in Google Drive rather than on a second local drive.

Data is encrypted by restic on the host before upload. See [Backup and Recovery Architecture](#9-backup-and-recovery-architecture) and [ADR 0002](decisions/0002-backup-strategy.md).

## 3. Proxmox Storage Architecture

The primary NVMe drive is partitioned using LVM.

Proxmox currently uses two storage locations.

### Current Storage Configuration

| Storage | Type | Capacity | Purpose |
|---|---|---:|---|
| local | Directory | ~93.94 GiB | ISOs, backups, container templates |
| local-lvm | LVM-thin | ~348.82 GiB | VM disks and LXC root filesystems |

### LVM Allocation

| Logical Volume | Capacity | Purpose |
|---|---:|---|
| pve-root | 96 GiB | Proxmox operating system |
| pve-swap | 8 GiB | Swap |
| pve-data | ~348.82 GiB | Thin-provisioned guest storage |

### Storage Design Decisions

- VM and container disks reside on `local-lvm`.
- ISO images and container templates reside on `local`.
- The existing root filesystem is not intended for long-term backup storage.
- The `local` storage keeps the two most recent weekly guest backups for fast restores.
- Off-site backups are stored in Google Drive.
- Thin-provisioned storage usage will be monitored to prevent over-allocation.

## 4. Virtualization Architecture

The environment separates infrastructure services into dedicated guests.

### Guest Resource Allocation

| Guest | Type | Services | vCPU | RAM | Disk |
|---|---|---|---:|---:|---:|
| dns | Unprivileged LXC | AdGuard Home | 1 | 512 MB | 4 GB |
| apps | Debian VM | Docker, Nginx Proxy Manager, Actual Budget | 4 | 8 GB | 32 GB |
| vault | Debian VM | Docker, Vaultwarden, Tailscale | 2 | 2 GB | 16 GB |
| tmpl-debian | VM Template | Golden Debian image | N/A | N/A | ~4 GB |

Monitoring and additional security services will be introduced in a later phase.

### Guest Responsibilities

#### dns

Provides network-wide DNS filtering and DNS management through AdGuard Home.

#### apps

Hosts general-purpose applications using Docker Compose.

Initial services include:

- Nginx Proxy Manager
- Actual Budget

Additional applications may be deployed here as the environment grows.

#### vault

Provides self-hosted password management through Vaultwarden and remote connectivity through Tailscale.

#### tmpl-debian

A standardized Debian golden image used to create future virtual machines consistently.

## 5. Network Architecture

```mermaid
flowchart LR
	internet((Internet))
	cf["Cloudflare<br/>DNS + DNS-01 certificates"]
	gd[("Google Drive<br/>encrypted backups")]
	ts["Tailscale tailnet"]
	router["Router<br/>gateway + DHCP"]
	clients["LAN clients"]
	remote["Phone / laptop<br/>away from home"]

	subgraph pve["pveLab (Proxmox VE)"]
		dns["dns (LXC)<br/>AdGuard Home"]
        	apps["apps (VM)<br/>Nginx Proxy Manager + Actual Budget"]
        	vault["vault (VM)<br/>Vaultwarden"]
	end

	internet --- router
	router --- clients
	router --- pve
	clients -- "DNS queries" --> dns
	clients -- "HTTPS to *.lab domain" --> apps
	remote --> ts --> vault
	apps -. "DNS-01 challenge" .-> cf
	pve -. "restic over rclone<br/>(every guest and the host)" .-> gd
```

*Guests will be built in phases 4-6*

The homelab uses static IP assignments for infrastructure guests.

The actual addressing plan is maintained in a private record and is not committed to the public repository.

### Network Components

| Component | Responsibility |
|---|---|
| Router | Gateway and DHCP |
| Proxmox | Hypervisor management |
| AdGuard Home | Internal DNS filtering |
| Cloudflare | Public DNS and DNS management |
| Tailscale | Secure remote connectivity |
| Google Drive | Encrypted off-site backups |

### Addressing

Static addresses will be assigned outside the router's DHCP allocation range.

The following components require reserved addresses:

- Proxmox host
- DNS container
- Applications VM
- Vault VM

### Domain and DNS

A personally owned domain is managed through Cloudflare.

The domain will support internal service naming and DNS-01 certificate validation.

Cloudflare API access is restricted to the required DNS permissions for the relevant zone.

### Remote Access

Tailscale provides secure remote connectivity to the homelab.

MagicDNS and HTTPS certificate functionality are enabled in the Tailscale administration console.

Public access to individual services will be evaluated separately rather than assumed to be necessary.

## 6. Application Architecture

Applications are deployed using Docker Compose on their designated guests.

Host-specific configuration is maintained under `hosts/`.

Shared infrastructure automation is maintained under `ansible/`.

Each application has its own Compose configuration to simplify independent deployment, updates, and maintenance.

Environment templates may be committed, but actual credentials and secrets must never be stored in Git.

## 7. Automation and Configuration Management

Ansible is used to manage common server configuration and application infrastructure.

Shared automation includes:

- User management
- SSH hardening
- System updates
- Fail2ban
- Docker installation
- Tailscale installation and configuration

Reusable roles are maintained centrally to avoid duplicating configuration between hosts.

## 8. Security Architecture

Security is incorporated throughout the infrastructure lifecycle.

Current practices include:

- Unprivileged LXC containers where appropriate.
- Dedicated guests for different service responsibilities.
- SSH-based administration.
- Tailscale for remote access.
- Cloudflare API tokens with restricted permissions.
- Gitleaks secret detection.
- Pre-commit YAML and formatting checks.
- Environment files excluded from version control.
- Documentation of security decisions and operational procedures.

Additional monitoring, vulnerability assessment, and host hardening will be introduced in later phases.

## 9. Backup and Recovery Architecture

Infrastructure is rebuilt from Git and Ansible, so backups cover only the data that cannot be recreated.

Backups are encrypted with restic and stored in Google Drive through rclone. The full reasoning is recorded in [ADR 0002: Backup Strategy](decisions/0002-backup-strategy.md).

### Backup Tiers

| Tier | Contents | Schedule | Retention | Estimated Size |
|---|---|---|---|---:|
| 1 — Application data | Vaultwarden data, Actual Budget data, Nginx Proxy Manager data and certificates, AdGuard Home configuration, Proxmox host configuration | Daily | 7 daily, 4 weekly | < 1 GB total |
| 2 — Guest images (optional) | Proxmox backups of `dns`, `apps`, and `vault` | Weekly | 2 on `local`, 4 in Google Drive | ~16–28 GB total |

Tier 1 runs on every guest and on `pveLab` from systemd timers deployed by the Ansible `restic_backup` role, into one shared restic repository. Tier 2 is not yet enabled.

### Recovery Objectives

- **Recovery point objective:** 1 day for application data, 7 days for guest images.
- **Retention:** approximately one month.

These objectives reflect the low impact of data loss: passwords change infrequently and budget entries can be re-entered manually.

The restore procedure is in [Restore From Backup](runbooks/restore-from-backup.md). The first restore drill passed on Nov 25, 2026, before real application data and credentials were introduced.

## 10. Future Expansion

Potential future additions include:

- Infrastructure monitoring.
- Security monitoring and auditing.
- Additional self-hosted applications.
- Automated backup verification.
- Optional local backup disk for faster restores.
- Network segmentation and VLANs.

New services should follow the existing documentation, security, and backup practices before being introduced into production use.
