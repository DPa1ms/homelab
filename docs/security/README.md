# Homelab Security Standards

## 1. Overview

Security is a core consideration throughout the homelab infrastructure.

This document defines the baseline security practices and standards that should be followed when deploying, configuring, and maintaining the infrastructure.

The goal is to minimize unnecessary exposure, protect sensitive information, isolate services, and maintain the ability to recover from security incidents or system failures.

Security practices will evolve as additional services and monitoring tools are introduced.

## 2. Security Principles

The homelab follows these core security principles:

- **Least Privilege:** Services and users should receive only the permissions necessary to perform their responsibilities.
- **Isolation:** Separate services into dedicated virtual machines or containers where practical.
- **Defense in Depth:** Use multiple security controls rather than relying on a single protection mechanism.
- **Secure by Default:** Avoid unnecessary services, open ports, and publicly exposed interfaces.
- **Credential Protection:** Never store passwords, API tokens, or private keys in version control.
- **Patch Management:** Keep systems and applications updated.
- **Recoverability:** Maintain backups and documented restoration procedures.
- **Documentation:** Record security decisions and significant configuration changes.

## 3. Access Control and Authentication

Administrative access should be restricted to trusted users and devices.

### General Requirements

- Use unique credentials for individual services.
- Avoid shared administrative accounts where practical.
- Use strong passwords.
- Enable multi-factor authentication wherever supported.
- Restrict administrative access to trusted networks.
- Review accounts and permissions periodically.
- Remove unused accounts and access tokens.

### Proxmox

The Proxmox management interface should not be exposed directly to the public internet.

Administrative access should be restricted to trusted local networks or secure remote connectivity.

### Password Management

Bitwarden cloud holds bootstrap and restore-critical credentials.

Vaultwarden provides self-hosted password management for day-to-day credentials.

Sensitive credentials must not be stored in Git.

## 4. SSH Security

SSH will be the primary method of remote administration for Linux guests. The SSH, firewall, and update baseline applied to every guest is documented in [Baseline Hardening](baseline-hardening.md).

### Requirements

- Prefer SSH key authentication.
- Use strong, unique SSH keys.
- Disable password authentication once key-based access has been verified and recovery access is available.
- Restrict root SSH login where practical.
- Keep SSH access limited to trusted networks.
- Avoid exposing SSH directly to the public internet.
- Review authorized keys periodically.

### Key Management

Private SSH keys must remain on trusted client devices.

Private keys must never be committed to the repository.

Public keys may be distributed to authorized servers.

## 5. Network Security

Network access should be limited to the services and devices that require it.

### General Requirements

- Use static addressing for infrastructure guests.
- Avoid unnecessary exposed ports.
- Restrict administrative interfaces.
- Use host and application firewalls where appropriate.
- Separate services according to their responsibilities.
- Document network changes.
- Review exposed services periodically.

### Remote Access

Tailscale provides secure remote connectivity.

Remote administration should use Tailscale or another appropriately secured access method rather than exposing management interfaces directly.

### Cloudflare

Cloudflare manages the homelab domain and will be used for DNS management and DNS-01 certificate validation.

API tokens must follow least-privilege principles.

The Cloudflare API token is restricted to the required DNS permissions for the relevant zone.

## 6. Secrets Management

Secrets must never be committed to the Git repository in plain text. Secrets that Ansible needs are committed only as Ansible Vault ciphertext. Where each secret lives, and how Ansible Vault is set up, is documented in [Secrets Management](secrets-management.md).

This includes:

- Passwords.
- API tokens.
- SSH private keys.
- Database credentials.
- Encryption keys.
- Application secrets.
- Recovery codes.
- Backup encryption passwords and cloud storage tokens.

### Repository Protection

The repository uses the following protections:

- `.gitignore` excludes sensitive files.
- Gitleaks scans for potential secrets.
- Pre-commit hooks run before commits.
- Environment templates use placeholder values.
- Actual environment files remain outside version control.

### Environment Files

Real `.env` files are never committed. A stack that needs one has a `.env.j2` template beside its compose file, for example:

```text
hosts/vault/compose/vaultwarden/.env.j2
```

Ansible renders the template on the server from inventory values, with mode `0600`. Private values such as real IP addresses and the tailnet name come from the gitignored inventory.

### Credential Storage

Bootstrap credentials are stored in Bitwarden until Vaultwarden is deployed and verified.

Secrets should be migrated only after Vaultwarden has working backups and a tested recovery procedure. That gate passed on Nov 25, 2026.

## 7. Operating System Hardening

Linux guests should follow a consistent security baseline.

### Requirements

- Install security updates regularly.
- Remove unnecessary packages and services.
- Use non-root administrative accounts where practical.
- Apply appropriate SSH restrictions.
- Configure unattended security updates where appropriate.
- Enable and configure Fail2ban where appropriate.
- Review system logs.
- Limit unnecessary listening services.

### Ansible

Ansible will be used to apply shared security configurations.

Common hardening tasks should be implemented through reusable roles rather than duplicated across individual guests.

## 8. Docker Security

Docker services must be deployed with security and isolation in mind. How the homelab keeps Docker's published ports from bypassing the firewall is documented in [Docker and the Firewall](docker-firewall.md).

### Requirements

- Use trusted container images.
- Avoid privileged containers unless absolutely necessary.
- Avoid mounting the Docker socket into application containers.
- Avoid running containers as root where supported.
- Use dedicated persistent data directories.
- Expose only required ports.
- Keep application images updated.
- Store secrets outside version control.
- Review container permissions and capabilities.

### Docker Compose

Each application should have its own Compose configuration.

This allows services to be independently managed and makes their configuration easier to audit.

## 9. Backup Security

Backups are essential for both availability and security.

### Requirements

- Back up virtual machines and containers.
- Back up important application data.
- Protect backup storage from unnecessary access.
- Maintain documented restoration procedures.
- Verify backup completion.
- Test restoration periodically.
- Keep additional copies outside the primary physical host where practical.

### Backup Protection

Backups should not be considered secure merely because they exist.

Access controls and protection against accidental deletion or ransomware must be considered.

Backups are stored off-site in Google Drive and protected by these controls:

- restic encrypts all backup data on the host before upload.
- The restic repository password is stored in Bitwarden cloud and on paper, never only in Vaultwarden.
- rclone uses the `drive.file` scope, so it can only access files it created.
- `rclone.conf` and the restic password file are readable only by root and are never committed to Git. Ansible deploys them from Ansible Vault values.
- Failed or missed backups trigger an alert through healthchecks.io, by ntfy and email.
- The Google account uses multi-factor authentication.

## 10. Security Auditing and Monitoring

### Tools and Activities

- Gitleaks for secret detection.
- Fail2ban for SSH brute-force protection on every host.
- CrowdSec for intrusion prevention on the reverse proxy host. See [Intrusion Prevention with CrowdSec](crowdsec.md).
- Uptime Kuma, healthchecks.io, and ntfy for availability monitoring and alerts. See [Uptime Monitoring with Uptime Kuma](uptime-kuma.md).
- Lynis for Linux security auditing.
- Wazuh SIEM with agents on every host, file integrity monitoring, vulnerability detection, and a CIS Debian 13 benchmark assessment. See [Security Monitoring with Wazuh](wazuh.md).
- System log review.
- Docker image and vulnerability review.
- Proxmox update monitoring.
- Network exposure reviews.

### Lynis

Lynis is used to assess Linux system security. The Proxmox host baseline is recorded in [Lynis Audit: pveLab](lynis-pvelab-before-after.md) (hardening index 60 → 63).

Audit results will be documented to establish a baseline and track improvements over time.

Audits should be performed after major hardening changes and periodically thereafter.

## 11. Incident Response

If a security incident is suspected:

1. Identify the affected host or service.
2. Restrict access where necessary to contain the incident.
3. Preserve relevant logs and evidence.
4. Identify potentially compromised credentials.
5. Revoke or rotate affected credentials.
6. Restore affected services from trusted backups if necessary.
7. Document the incident and corrective actions.

Compromised credentials must not be reused.

## 12. Security Checklist

The following checklist tracks the implementation of the security baseline.

### Repository Security

- [x] `.gitignore` configured.
- [x] Gitleaks pre-commit hook installed.
- [x] Gitleaks detection tested.
- [x] YAML validation configured.
- [x] GitHub Actions security workflow implemented.
- [ ] Regular repository secret scanning verified.

### Account Security

- [x] Bitwarden configured for bootstrap credentials.
- [x] Tailscale account created.
- [x] Tailscale connectivity verified.
- [x] Cloudflare API token created with restricted permissions.
- [x] SSH key authentication configured on all guests.
- [ ] Multi-factor authentication reviewed for all relevant services.
- [ ] Google account multi-factor authentication verified.

### Infrastructure Security

- [x] Proxmox host hardening reviewed.
- [x] Debian guest hardening implemented.
- [x] Ansible security roles implemented.
- [x] Fail2ban configured.
- [x] Firewall rules reviewed.
- [x] Docker security baseline implemented.

### Backup Security

- [x] Google Drive backup destination configured.
- [x] Backup schedules implemented.
- [x] Backup restoration tested.
- [x] Restic repository password stored outside the homelab.
- [x] Backup failure alerts configured.

### Monitoring

- [x] Lynis baseline audit completed.
- [x] Service monitoring and phone alerts implemented (Uptime Kuma, ntfy).
- [x] Intrusion prevention on the reverse proxy implemented (CrowdSec).
- [x] Security monitoring implemented (Wazuh).
- [x] CIS benchmark baseline recorded (Wazuh SCA, `cis_debian13`).
- [ ] Periodic security review scheduled.

## 13. Related Documentation

- [Homelab Architecture](../architecture.md)
- [Proxmox Host Setup](../proxmox/host-setup.md)
- [DNS Host](../hosts/dns.md)
- [Applications Host](../hosts/apps.md)
- [Vault Host](../hosts/vault.md)
- [Monitoring Host](../hosts/mon.md)
- [SIEM Host](../hosts/siem.md)
- [Runbooks](../runbooks/README.md)
