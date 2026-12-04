# Homelab Runbooks

## 1. Overview

The runbooks directory contains operational procedures for maintaining, troubleshooting, and recovering the homelab infrastructure.

Runbooks provide repeatable instructions for common administrative tasks and unexpected incidents.

The goal is to make infrastructure maintenance predictable and ensure that important recovery procedures are documented before they are needed.

Runbooks should be updated whenever infrastructure changes affect an existing procedure.

## 2. Runbook Standards

All operational procedures should follow these principles:

- Provide clear, repeatable instructions.
- Identify the affected host or service.
- Document prerequisites and required access.
- Include verification steps.
- Identify potential risks before performing disruptive operations.
- Include recovery or rollback instructions where practical.
- Never include passwords, API tokens, or other secrets.

Procedures should be tested before being considered complete.

## 3. Proxmox Maintenance

### 3.1 System Updates

Proxmox should receive regular updates to maintain security and stability.

General maintenance procedure:

1. Review available updates.
2. Check the current state of running guests.
3. Confirm that recent backups exist.
4. Review update documentation for potentially disruptive changes.
5. Apply updates during a suitable maintenance window.
6. Reboot if required.
7. Verify that Proxmox and its guests are functioning correctly.

Useful commands:

Check the Proxmox version:

```bash
pveversion -v
```

Refresh package information:

```bash
apt update
```

Review available updates:

```bash
apt list --upgradable
```

Apply updates only after reviewing the proposed changes:

```bash
apt full-upgrade
```

### 3.2 Storage Monitoring

Monitor storage utilization regularly.

Useful commands:

```bash
pvesm status
```

```bash
df -h
```

```bash
lsblk
```

```bash
lvs -a
```

Pay particular attention to:

- Root filesystem utilization.
- LVM-thin pool utilization.
- Backup storage capacity.
- Thin-provisioned disk allocation.

Do not allow the thin pool to become completely full.

## 4. Virtual Machine and Container Management

### 4.1 Guest Status

Guest status can be reviewed through the Proxmox web interface.

The Proxmox command-line tools can also be used.

List virtual machines:

```bash
qm list
```

List containers:

```bash
pct list
```

### 4.2 Guest Maintenance

Before performing maintenance on a guest:

1. Identify the affected guest.
2. Review its running services.
3. Confirm that a recent backup exists.
4. Notify anyone who may depend on the service.
5. Perform the maintenance.
6. Verify that the guest and its services are functioning.

Avoid unnecessary reboots of infrastructure services such as DNS.

## 5. Application Maintenance

Docker applications are maintained independently through their respective Compose directories.

### 5.1 Updating Applications

General update procedure:

1. Identify the application being updated.
2. Review the image release notes.
3. Confirm that application data is backed up.
4. Review the current Compose configuration.
5. Pull the updated image.
6. Recreate the affected service.
7. Verify application functionality.
8. Review logs for errors.

Example commands:

Navigate to the application directory:

```bash
cd /path/to/application
```

Pull updated images:

```bash
docker compose pull
```

Review the Compose configuration:

```bash
docker compose config
```

Recreate the application:

```bash
docker compose up -d
```

Review running containers:

```bash
docker compose ps
```

Review application logs:

```bash
docker compose logs --tail=100
```

The actual application paths will depend on the host directory structure.

### 5.2 Application Troubleshooting

When an application becomes unavailable:

1. Verify that the guest is running.
2. Check Docker container status.
3. Review application logs.
4. Check network connectivity.
5. Verify reverse proxy configuration if applicable.
6. Check available storage.
7. Restore from backup if necessary.

## 6. Backup and Recovery

Backup and recovery procedures are critical to the reliability of the homelab.

Backups are encrypted with restic and stored in Google Drive through rclone. See [ADR 0002](../decisions/0002-backup-strategy.md) for the full design.

Each host runs its backup from a systemd timer and has a wrapper, `hrestic`, that loads the repository settings. Useful commands on any host:

```bash
sudo hrestic snapshots                          # list snapshots for all hosts
sudo hrestic stats --mode raw-data              # space used in Google Drive
systemctl list-timers 'homelab-*'               # next scheduled runs
journalctl -u homelab-backup -n 50 --no-pager   # last backup's output
sudo systemctl start homelab-backup             # run a backup now
```

Failed or missed backups are reported through healthchecks.io, by ntfy and email.

### 6.1 Backup Requirements

The backup strategy covers:

- Application persistent data (Vaultwarden, Actual Budget, Nginx Proxy Manager).
- Docker Compose configurations.
- Important system configurations (AdGuard Home, Proxmox host).
- Proxmox virtual machines and LXC containers (optional Tier 2, not yet enabled).

Recovery material (the restic password) is kept outside the homelab.

Secrets must be handled securely during backup operations.

### 6.2 Backup Verification

Backups should be checked regularly.

Verification should include:

- Confirming backup jobs completed successfully.
- Checking backup file availability.
- Reviewing storage utilization.
- Performing periodic restoration tests.

A successful backup job does not guarantee that a backup can be restored.

### 6.3 Restoration

General restoration procedure:

1. Identify the failed guest or application.
2. Identify the most recent known-good backup.
3. Confirm the backup is accessible.
4. Review the restoration requirements.
5. Restore to the appropriate destination.
6. Verify service functionality.
7. Document the restoration.

The detailed procedure, with the results of each restore drill, is in [Restore From Backup](restore-from-backup.md).

### 6.4 Responding to Monitoring Alerts

Uptime Kuma alerts through ntfy. Which alerts fire together shows where to start; the full table is in [ADR 0003](../decisions/0003-monitoring-and-alerting.md#reading-the-alerts).

| Alerts | Where to start |
|---|---|
| A host's ping and all its services | The guest itself: Proxmox console, state, resources |
| Services only, the host still pings | The application: containers, logs, Nginx Proxy Manager |
| The DNS check and every `*.lab` check | AdGuard Home; see [DNS Is Down](dns-down.md) |
| Everything, including `pveLab` | The Proxmox host or the network |
| healthchecks.io reports `mon` silent | `mon` itself |
| A CrowdSec ban | See [Unblock a Banned Address](crowdsec-unban.md) |
| A Wazuh alert (level 10 or higher) | Open the event in the Wazuh dashboard (`wazuh.lab`) to see the host, rule, and full log line, then follow [Security Incident Response](#9-security-incident-response) if it is not explained by your own activity |

## 7. DNS Maintenance

AdGuard Home provides DNS filtering and DNS management for the homelab.

When DNS becomes unavailable:

1. Verify that the DNS container is running.
2. Check container resource utilization.
3. Verify network connectivity.
4. Check AdGuard Home service status.
5. Review application logs.
6. Test DNS resolution.
7. Verify router DNS configuration.

Useful test command:

```bash
nslookup example.com
```

A DNS outage may affect access to multiple services, so DNS should be treated as critical infrastructure. The full procedure, including how to restore service quickly by moving DNS back to the router, is in [DNS Is Down](dns-down.md).

## 8. Reverse Proxy and Certificate Maintenance

Nginx Proxy Manager on `apps` manages reverse proxy configurations and the `*.lab` wildcard certificate.

Certificates are issued and renewed by Let's Encrypt using DNS-01 validation through Cloudflare. The full procedure, including how to replace the Cloudflare API token, is in [Certificate Renewal](certificate-renewal.md).

### Certificate Troubleshooting

When certificate issuance or renewal fails:

1. Identify the affected domain.
2. Check certificate expiration.
3. Verify Cloudflare API token validity.
4. Confirm the token has the required DNS permissions.
5. Review DNS records.
6. Check Nginx Proxy Manager logs.
7. Review certificate issuance errors.

Never place Cloudflare API tokens in documentation or version control.


## 9. Security Incident Response

If suspicious activity or a potential compromise is detected:

1. Identify the affected system.
2. Restrict access where necessary to contain the incident.
3. Preserve relevant logs.
4. Identify potentially compromised credentials.
5. Revoke or rotate affected credentials.
6. Assess the integrity of affected services.
7. Restore from trusted backups if necessary.
8. Document the incident and corrective actions.

Do not assume that simply restarting a compromised service resolves the underlying issue.

## 10. Documentation Maintenance

Runbooks should evolve alongside the infrastructure.

Whenever a new service is deployed:

- Document its startup and shutdown procedures.
- Record its configuration location.
- Document its backup requirements.
- Record common troubleshooting steps.
- Document its recovery procedure.

Runbooks should be reviewed after significant infrastructure changes.

## 11. Planned Runbooks

The following procedures will be expanded into dedicated documents as the infrastructure develops.

| Runbook | Description | Status |
|---|---|---|
| Proxmox maintenance | Host updates and maintenance | Initial documentation |
| Guest management | VM and LXC administration | Initial documentation |
| Application updates | Docker application maintenance | Initial documentation |
| Backup and recovery | [Restore From Backup](restore-from-backup.md) | Documented, tested Nov 25, 2026 |
| DNS troubleshooting | [DNS Is Down](dns-down.md) | Documented, not yet tested |
| Certificate renewal | [Certificate Renewal](certificate-renewal.md) | Documented, not yet tested |
| Security incident response | Incident containment and recovery | Initial documentation |
| CrowdSec bans | [Unblock a Banned Address](crowdsec-unban.md) | Documented, tested Dec 4, 2026 |

## 12. Related Documentation

- [Homelab Architecture](../architecture.md)
- [Proxmox Host Setup](../proxmox/host-setup.md)
- [DNS Host](../hosts/dns.md)
- [Applications Host](../hosts/apps.md)
- [Vault Host](../hosts/vault.md)
- [Monitoring Host](../hosts/mon.md)
- [SIEM Host](../hosts/siem.md)
- [Security Documentation](../security/README.md)
