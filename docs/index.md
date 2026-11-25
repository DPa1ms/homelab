# Homelab Documentation

Welcome to the documentation for my self-hosted homelab infrastructure.

This project uses Proxmox VE as its hypervisor and focuses on virtualization, networking, automation, security, and self-hosted applications.

The documentation serves as the central reference for infrastructure configuration, architectural decisions, operational procedures, and troubleshooting.

---

## Project Overview

The homelab runs on an HP EliteDesk 800 G6 Mini with Proxmox VE managing dedicated virtual machines and Linux containers.

The infrastructure is designed around:

- Service isolation through virtual machines and containers.
- Centralized configuration management using Ansible.
- Containerized application deployment using Docker Compose.
- Secure remote connectivity through Tailscale.
- DNS management and filtering through AdGuard Home.
- Centralized documentation using MkDocs.
- Version-controlled infrastructure configuration.
- Documented backup and recovery procedures.

For detailed hardware and network information, see the [Architecture Documentation](architecture.md).

## Hardware Overview

| Component | Specification |
|---|---|
| Host | HP EliteDesk 800 G6 Mini |
| Hypervisor | Proxmox VE |
| CPU | Intel Core i7-10700 |
| CPU Cores | 8 cores / 16 threads |
| Memory | 32 GB |
| Primary Storage | 512 GB WD PC SN730 NVMe SSD |
| Backup Storage | Google Drive (encrypted, off-site) |

## Infrastructure Overview

The infrastructure is divided into dedicated guests based on service responsibilities.

| Guest | Platform | Primary Services |
|---|---|---|
| dns | Unprivileged LXC | AdGuard Home |
| apps | Debian VM | Docker, Nginx Proxy Manager, Actual Budget |
| vault | Debian VM | Docker, Vaultwarden, Tailscale |
| tmpl-debian | VM Template | Golden Debian image |

Additional monitoring and security services will be introduced in a later phase.

## Documentation Navigation

### Infrastructure

- [Architecture](architecture.md) — Hardware, storage, networking, and infrastructure design.
- [Proxmox Host Setup](proxmox/host-setup.md) — Hypervisor installation and configuration.

### Hosts

- [DNS Host](hosts/dns.md) — AdGuard Home configuration and DNS management.
- [Applications Host](hosts/apps.md) — Docker applications and reverse proxy.
- [Vault Host](hosts/vault.md) — Vaultwarden and Tailscale.

### Security

- [Security Documentation](security/README.md) — Security practices, hardening, and auditing.

### Operations

- [Runbooks](runbooks/README.md) — Maintenance, troubleshooting, backup, and recovery procedures.
- [Restore From Backup](runbooks/restore-from-backup.md) — Restoring data from the encrypted Google Drive backups, with drill results.

### Architectural Decisions

- [ADR 0001: Hypervisor and Repository Architecture](decisions/0001-hypervisor-and-layout.md) — Reasons behind the selected infrastructure and repository design.
- [ADR 0002: Backup Strategy](decisions/0002-backup-strategy.md) — Encrypted off-site backups to Google Drive.

## Technology Stack

| Category | Technology |
|---|---|
| Hypervisor | Proxmox VE |
| Operating System | Debian |
| Containerization | Docker |
| Container Management | Docker Compose |
| Automation | Ansible |
| DNS | AdGuard Home |
| Reverse Proxy | Nginx Proxy Manager |
| Budget Management | Actual Budget |
| Password Management | Vaultwarden |
| Remote Access | Tailscale |
| DNS Management | Cloudflare |
| Documentation | MkDocs |
| Version Control | Git and GitHub |
| Secret Detection | Gitleaks |
| Backups | restic and rclone to Google Drive |

## Project Roadmap

The infrastructure is being implemented in phases to ensure that documentation, security, and backup procedures are established before deploying sensitive services.

| Phase | Description | Status |
|---|---|---|
| 0 | Preparation and repository foundation | Complete |
| 1 | Wiki and Docs pipeline | Complete |
| 2 | Proxmox host install and hardening | Complete |
| 3 | Debian template and Ansible baseline | Complete |
| 4 | DNS infrastructure | Complete |
| 5 | Applications infrastructure | Complete |
| 6 | Password management infrastructure | Complete |
| 7 | Backup and recovery implementation | Complete |
| 8 | Monitoring and security improvements | Pending |
| 9 | Final hardening and publishing | Pending |
| 10 | Platform migrations (own Google OAuth client for backups, documentation site generator) | Pending |

Each phase has its own completion criteria, documentation requirements, and Git commit.

## Security Principles

Security is considered throughout the infrastructure lifecycle.

Core principles include:

- Never commit passwords, API tokens, private keys, or other secrets.
- Use restricted API permissions wherever possible.
- Keep services isolated according to their responsibilities.
- Use secure remote access rather than unnecessarily exposing management interfaces.
- Maintain regular system updates.
- Document configuration changes and security decisions.
- Establish working backups before introducing sensitive application data.

## Repository Structure

The Git repository is organized to separate host-specific configuration from shared automation and documentation.

```text
homelab/
├── README.md
├── mkdocs.yml
├── docs/
│   ├── architecture.md
│   ├── decisions/
│   ├── hosts/
│   ├── proxmox/
│   ├── runbooks/
│   └── security/
├── hosts/
│   ├── dns/
│   ├── apps/
│   └── vault/
└── ansible/
    ├── inventory/
    ├── roles/
    └── playbooks/
```

## Documentation Maintenance

Documentation should be updated whenever infrastructure configuration changes.

Each implementation phase should include:

1. Completing the required infrastructure tasks.
2. Verifying the resulting configuration.
3. Updating the relevant documentation.
4. Passing repository validation checks.
5. Committing the completed work to Git.

The goal is to maintain documentation that accurately reflects the running infrastructure rather than relying on outdated assumptions.
