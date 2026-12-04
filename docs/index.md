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
| mon | Unprivileged LXC | Docker, Uptime Kuma, Tailscale |
| siem | Debian VM | Wazuh SIEM (indexer, manager, dashboard) |
| tmpl-debian | VM Template | Golden Debian image |

`apps` also runs CrowdSec, which bans attacking addresses on its firewall. Every host, including the Proxmox host, runs a Wazuh agent that reports to `siem`.

## Documentation Navigation

### Infrastructure

- [Architecture](architecture.md) — Hardware, storage, networking, and infrastructure design.
- [Proxmox Host Setup](proxmox/host-setup.md) — Hypervisor installation and configuration.

### Hosts

- [DNS Host](hosts/dns.md) — AdGuard Home configuration and DNS management.
- [Applications Host](hosts/apps.md) — Docker applications and reverse proxy.
- [Vault Host](hosts/vault.md) — Vaultwarden and Tailscale.
- [Monitoring Host](hosts/mon.md) — Uptime Kuma and alerting.
- [SIEM Host](hosts/siem.md) — Wazuh server.

### Security

- [Security Documentation](security/README.md) — Security practices, hardening, and auditing.
- [Uptime Monitoring](security/uptime-kuma.md) — Layered checks and phone alerts.
- [Intrusion Prevention](security/crowdsec.md) — CrowdSec on the reverse proxy.
- [Security Monitoring](security/wazuh.md) — Wazuh, file integrity, and the CIS benchmark baseline.

### Operations

- [Runbooks](runbooks/README.md) — Maintenance, troubleshooting, backup, and recovery procedures.
- [Restore From Backup](runbooks/restore-from-backup.md) — Restoring data from the encrypted Google Drive backups, with drill results.
- [Unblock a Banned Address](runbooks/crowdsec-unban.md) — Removing a CrowdSec ban.

### Architectural Decisions

- [ADR 0001: Hypervisor and Repository Architecture](decisions/0001-hypervisor-and-layout.md) — Reasons behind the selected infrastructure and repository design.
- [ADR 0002: Backup Strategy](decisions/0002-backup-strategy.md) — Encrypted off-site backups to Google Drive.
- [ADR 0003: Monitoring, Alerting, and Intrusion Prevention](decisions/0003-monitoring-and-alerting.md) — Uptime Kuma, layered checks, ntfy alerts, and CrowdSec.
- [ADR 0004: Network Segmentation and Address Plan](decisions/0004-network-segmentation.md) — Why there are no VLANs, and how addresses identify traffic.
- [ADR 0005: Security Monitoring with Wazuh](decisions/0005-siem-with-wazuh.md) — Wazuh deployed with Ansible, agents on every host, and the CIS benchmark.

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
| Monitoring | Uptime Kuma, healthchecks.io |
| Alerts | ntfy |
| Intrusion Prevention | CrowdSec, Fail2ban |
| Security Monitoring (SIEM) | Wazuh |
| Hardening Benchmark | CIS Debian 13 (Wazuh SCA) |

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
| 8 | Monitoring and security improvements | In Progress |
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
│   ├── mon/
│   ├── siem/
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
