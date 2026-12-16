# Homelab

A self-hosted lab on Proxmox VE, built as a cybersecurity student to practise what defending real infrastructure takes: hardening, monitoring, intrusion prevention, backups that are actually restored, and documenting every decision. Every host is configured with Ansible, and every phase ends with tests before moving on.

**Documentation site:** <https://dpa1ms.github.io/homelab/>

## What This Demonstrates

| Area | What was built | Evidence |
|---|---|---|
| **Security monitoring** | Wazuh SIEM with agents on all six hosts, including the hypervisor: log collection, file integrity monitoring (with who-data on VMs), vulnerability detection, and a CIS Debian 13 benchmark baseline. Serious alerts go to a phone | [Security Monitoring with Wazuh](docs/security/wazuh.md) |
| **Intrusion prevention** | CrowdSec on the reverse proxy host, with bans enforced on Docker-published ports as well as the host; tested from a non-whitelisted device | [Intrusion Prevention](docs/security/crowdsec.md) |
| **Backup and recovery** | restic backups, encrypted on each host before going off-site; restore drills timed end to end | [Restore From Backup](docs/runbooks/restore-from-backup.md) |
| **Hardening and least privilege** | Default-drop firewalls at two layers (Proxmox and UFW), admin-only IP sets, key-only SSH, two-factor authentication, the password manager reachable only over Tailscale with a tag-based policy; Lynis audit before and after | [Security](docs/security/README.md) |
| **Infrastructure as code** | Ansible roles for every host; Wazuh deployed with the vendor's roles from a pinned git submodule; runs are idempotent; lint and secret scanning in CI | [Architecture](docs/architecture.md) |
| **Secrets management** | Ansible Vault for every secret, nothing in plain text in Git, Gitleaks in pre-commit and CI | [Secrets Management](docs/security/secrets-management.md) |
| **Engineering decisions** | Architecture Decision Records for the hypervisor layout, backups, monitoring, network design, and the SIEM, each with the options considered and the trade-offs | [Decisions](docs/decisions/0001-hypervisor-and-layout.md) |

Each write-up includes the problems found while building it and how they were fixed, for example a Wazuh integration that was configured correctly but never delivered an alert, and a heartbeat check that misread a backup's state.

## Infrastructure

One HP EliteDesk 800 G6 Mini (i7-10700, 32 GB RAM, 512 GB NVMe) running Proxmox VE:

| Guest | Platform | Primary Services |
|---|---|---|
| dns | Unprivileged LXC | AdGuard Home |
| apps | Debian VM | Docker, Nginx Proxy Manager, Actual Budget, CrowdSec |
| vault | Debian VM | Docker, Vaultwarden, Tailscale |
| mon | Unprivileged LXC | Docker, Uptime Kuma, Tailscale |
| siem | Debian VM | Wazuh SIEM (indexer, manager, dashboard) |
| tmpl-debian | VM Template | Golden Debian image |

Every host, including the Proxmox host, runs a Wazuh agent and backs up nightly. Nothing is exposed to the internet: lab services are reached on the LAN through the reverse proxy, and the password manager only over Tailscale. See [Architecture](docs/architecture.md) for the diagram, storage, and network design.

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
- **Backups:** restic and rclone to Google Drive
- **Monitoring and Alerts:** Uptime Kuma, healthchecks.io, ntfy
- **Intrusion Prevention:** CrowdSec, Fail2ban
- **Security Monitoring:** Wazuh SIEM, CIS Debian 13 benchmark
- **Documentation:** MkDocs
- **CI and Code Quality:** GitHub Actions, pre-commit, Gitleaks, yamllint, ansible-lint

## Repository Structure

```text
homelab/
├── docs/          # Project wiki: architecture, hosts, security write-ups, runbooks, decisions
├── hosts/         # Host-specific files: Compose stacks, Wazuh rules, example configurations
├── ansible/       # Playbooks, roles, and inventory (real inventory and secrets stay private)
│   └── vendor/    # Wazuh's Ansible roles, a git submodule pinned to v4.14.11
├── .github/       # GitHub Actions workflows
└── mkdocs.yml     # Documentation site configuration
```

## Using This Repository

The repository is written for this lab, but the roles are general:

```bash
git clone --recurse-submodules https://github.com/DPa1ms/homelab.git
cd homelab/ansible
cp inventory/hosts.yml.example inventory/hosts.yml   # then fill in your own hosts
```

Secrets are Ansible Vault values; each `*.example` file shows the variables a role expects. The [host pages](docs/hosts/dns.md) describe the manual steps (creating each guest in Proxmox) that come before the playbooks.

## Security Practices

- Secrets and credentials never appear in Git in plain text
- Gitleaks scans every commit locally and in CI
- YAML, Ansible, and documentation builds are checked by pre-commit and GitHub Actions
- Vaultwarden is reachable only over Tailscale, with a least-privilege access policy
- Uptime Kuma and healthchecks.io send outage and backup alerts to a phone
- CrowdSec bans attacking addresses on the reverse proxy host, including on Docker-published ports
- Wazuh collects security events from every host and sends serious alerts to a phone
- Backups are encrypted before leaving the host, and restores are tested

## Documentation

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

The lab is built in phases, each with a checklist that must pass before the next begins.

- **Done:** Proxmox hardening, the golden template and Ansible, DNS, applications, the password manager, encrypted backups with restore drills, uptime monitoring, CrowdSec, and the Wazuh SIEM.
- **Next:** a purple-team exercise from a Kali laptop on the network, attacking the lab and recording what was blocked, detected, and alerted; then final hardening measured against the Lynis and CIS baselines.

Progress by phase is on the [documentation home page](docs/index.md).

## License

[MIT](LICENSE)
