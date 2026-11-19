# ADR 0001: Hypervisor and Repository Architecture

**Date:** 11/18/26
**Status:** Accepted
**Decision:** Proxmox VE with a hybrid repository structure

## Context

The homelab requires a virtualization platform capable of hosting multiple isolated services while remaining manageable on relatively modest hardware.

The infrastructure also needs a maintainable configuration repository that supports documentation, automation, version control, and future expansion.

The primary goals are:

- Run multiple isolated services on a single physical host.
- Separate infrastructure services from application workloads.
- Automate repeatable configuration tasks.
- Maintain centralized documentation.
- Keep service-specific configurations organized.
- Support future expansion.

## Decision 1: Hypervisor

Proxmox VE was selected as the primary hypervisor.

### Reasons

- Supports both virtual machines and Linux containers.
- Provides a centralized web-based management interface.
- Supports LVM-thin storage.
- Includes integrated backup functionality.
- Supports snapshots and guest management.
- Provides an API for future automation.
- Has an established community and extensive documentation.

### Alternatives Considered

- **VMware ESXi:** Considered but not selected due to preference for Proxmox's integrated open-source ecosystem.
- **Bare-metal Debian with Docker:** Not selected because it would provide less separation between the physical host and individual workloads.

### Consequences

Proxmox becomes the foundation of the infrastructure.

The physical host will primarily manage virtualization and storage rather than directly hosting application services.

## Decision 2: Guest Separation

Services will be separated into dedicated virtual machines and containers based on their responsibilities.

### Planned Guest Structure

| Guest | Platform | Responsibility |
|---|---|---|
| dns | Unprivileged LXC | AdGuard Home and DNS |
| apps | Debian VM | Docker applications |
| vault | Debian VM | Vaultwarden and Tailscale |
| tmpl-debian | VM Template | Standardized Debian image |

### Reasons

- Reduces the impact of individual service failures.
- Separates infrastructure services from application workloads.
- Allows independent maintenance and updates.
- Simplifies backup and restoration.
- Provides flexibility when allocating resources.
- Makes future service expansion easier.

### Consequences

Each guest requires independent resource allocation, maintenance, and backup planning.

Some additional storage and memory overhead is expected in exchange for isolation.

## Decision 3: Standard Operating System

Debian was selected as the standard operating system for virtual machines.

### Reasons

- Stable release cycle.
- Low resource requirements.
- Strong Docker and Ansible support.
- Extensive documentation.
- Consistent configuration across guests.
- Suitable foundation for server workloads.

### Consequences

Debian will be used for application and infrastructure VMs unless a specific service requires another operating system.

## Decision 4: Containerized Applications

Docker Compose was selected for application deployment.

### Reasons

- Declarative application configuration.
- Simple service deployment and maintenance.
- Independent Compose projects for individual applications.
- Portable configuration.
- Integration with Ansible.
- Broad application ecosystem.

Each application will have its own Compose directory under its designated host.

### Consequences

Application configurations must be maintained consistently.

Persistent application data, environment variables, and backup requirements must be documented for each service.

## Decision 5: Shared Ansible Architecture

Ansible configuration will be maintained centrally rather than duplicated inside individual host directories.

### Reasons

Common infrastructure tasks are shared between virtual machines.

Examples include:

- User management.
- SSH hardening.
- System updates.
- Fail2ban.
- Docker installation.
- Tailscale configuration.

Centralized roles prevent duplicated code and ensure that improvements can be applied consistently.

### Consequences

Host-specific variables will be maintained separately through inventory and host variables.

Reusable roles will remain in a shared `ansible/roles/` directory.

## Decision 6: Centralized Documentation

MkDocs will be used to maintain a single documentation site.

All project documentation will reside under the central `docs/` directory.

### Reasons

- Provides one searchable documentation site.
- Keeps documentation separate from service configuration.
- Supports GitHub Pages publishing.
- Allows consistent navigation.
- Avoids maintaining multiple independent documentation sites.

Host-specific directories will contain concise README files linking to their corresponding wiki pages.

### Consequences

All architectural documentation, runbooks, security documentation, and host documentation must follow the central documentation structure.

## Decision 7: Hybrid Repository Structure

A hybrid repository layout was selected.

Host-specific configurations remain under `hosts/`, while shared automation and documentation remain at the repository root.

### Reasons

A fully per-host repository structure would duplicate shared automation and fragment documentation.

The hybrid structure provides:

- Clear ownership of host-specific configurations.
- Shared Ansible roles and playbooks.
- One centralized MkDocs site.
- Easier maintenance.
- Consistent configuration management.

### Repository Layout

```text
homelab/
├── README.md
├── mkdocs.yml
├── docs/
├── hosts/
│   ├── dns/
│   ├── apps/
│   └── vault/
└── ansible/
    ├── inventory/
    ├── roles/
    └── playbooks/
```
