# Homelab

This is my self-hosted homelab built on Proxmox VE. It is focused on learning infrastructure management, networking, automation, security, and self-hosted services.

## Project Goals

- Build and maintain a self-hosted environment
- Learn virtualization and Linux administration
- Automate configuration and deployment with Ansible
- Deploy containerized applications using Docker Compose
- Implement secure remote access using Tailscale
- Maintain reliable backups, documentation, and recovery procedures

## Infrastructure Overview

The homelab runs on an HP EliteDesk 800 G6 Mini using Proxmox VE as its hypervisor.

| Guest | Platform | Primary Services |
|---|---|---|
| dns | Unprivileged LXC | AdGuard Home |
| apps | Debian VM | Docker, Nginx Proxy Manager, Actual Budget |
| vault | Debian VM | Docker, Vaultwarden, Tailscale |
| mon | Unprivileged LXC | Docker, Uptime Kuma, Tailscale |
| siem | Debian VM | Wazuh SIEM (indexer, manager, dashboard) |
| tmpl-debian | VM Template | Golden Debian image |

`apps` also runs CrowdSec. Every host, including the Proxmox host, runs a Wazuh agent that reports to `siem`.

For detailed hardware specifications, storage allocation, and network architecture, see [Architecture Documentation](docs/architecture.md).

## Repository Structure

```text
homelab/
├── docs/          # Project wiki and documentation
├── hosts/         # Host-specific service configurations
├── ansible/       # Shared infrastructure automation
├── .github/       # GitHub Actions workflows
├── mkdocs.yml     # Documentation site configuration
└── README.md      # Project overview
```

## Technology Stack

- **Hypervisor:** Proxmox VE
- **Operating Systems:** Debian
- **Containers:** Docker and LXC
- **Container Management:** Docker Compose
- **Automation:** Ansible
- **Reverse Proxy:** Nginx Proxy Manager
- **DNS:** AdGuard Home
- **Remote Access:** Tailscale
- **Password Management:** Vaultwarden
- **Documentation:** MkDocs
- **Version Control:** Git and GitHub
- **Secret Detection:** Gitleaks
- **Backups:** restic and rclone to Google Drive
- **Monitoring and Alerts:** Uptime Kuma, healthchecks.io, ntfy
- **Intrusion Prevention:** CrowdSec, Fail2ban
- **Security Monitoring:** Wazuh SIEM, CIS Debian 13 benchmark

## Security Practices

- Secrets and credentials are excluded from Git
- Gitleaks scans staged changes before commits
- YAML validation and formatting checks run through pre-commit
- Vaultwarden is reachable only over Tailscale, with a least-privilege access policy
- Uptime Kuma and healthchecks.io send outage and backup alerts to a phone
- CrowdSec bans attacking addresses on the reverse proxy host, including on Docker-published ports
- Wazuh collects security events from every host, with file integrity monitoring, vulnerability detection, and a CIS benchmark baseline; serious alerts go to a phone
- Infrastructure configuration is managed through version control
- Backups are encrypted before leaving the host, and restores are tested

## Documentation

The project wiki is maintained using MkDocs.

| Documentation | Description |
|---|---|
| [Architecture](docs/architecture.md) | Hardware, storage, networking, and infrastructure design |
| [Proxmox Setup](docs/proxmox/host-setup.md) | Hypervisor installation and configuration |
| [DNS Host](docs/hosts/dns.md) | AdGuard Home configuration |
| [Applications Host](docs/hosts/apps.md) | Docker applications and reverse proxy |
| [Vault Host](docs/hosts/vault.md) | Vaultwarden and Tailscale |
| [Monitoring Host](docs/hosts/mon.md) | Uptime Kuma and alerting |
| [SIEM Host](docs/hosts/siem.md) | Wazuh server |
| [Security](docs/security/README.md) | Security practices and hardening |
| [Uptime Monitoring](docs/security/uptime-kuma.md) | Layered checks and phone alerts |
| [Intrusion Prevention](docs/security/crowdsec.md) | CrowdSec on the reverse proxy |
| [Security Monitoring](docs/security/wazuh.md) | Wazuh and the CIS benchmark baseline |
| [Runbooks](docs/runbooks/README.md) | Maintenance and recovery procedures |
| [Restore From Backup](docs/runbooks/restore-from-backup.md) | Restoring from the encrypted off-site backups |

## Project Status

Phases 0–7 are complete. Currently in **Phase 8 — Monitoring and Security Improvements**.

The infrastructure will be built incrementally, with each phase requiring documented completion criteria before proceeding.

See the project wiki and roadmap for implementation progress.
