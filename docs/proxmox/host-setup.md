# Proxmox VE Host Setup

## 1. Overview

This document describes the installation and configuration of the Proxmox VE hypervisor running on the homelab's physical host.

The hypervisor provides the virtualization platform for all homelab virtual machines and Linux containers.

### Host Information

| Component | Specification |
|---|---|
| Manufacturer | HP |
| Model | EliteDesk 800 G6 Mini |
| Hostname | pveLab |
| Hypervisor | Proxmox VE |
| CPU | Intel Core i7-10700 |
| CPU Cores | 8 cores / 16 threads |
| Memory | 32 GB |
| Primary Storage | 512 GB WD PC SN730 NVMe SSD |

## 2. Installation

Proxmox VE is installed directly on the physical host using the official Proxmox VE installation ISO.

### Installation Considerations

- Verify the downloaded ISO checksum before installation.
- Use the dedicated NVMe SSD for the Proxmox installation.
- Configure a static management IP address.
- Set an appropriate hostname.
- Configure the correct time zone.
- Use a strong administrative password.
- Record installation details securely.

### Installation Status

- [x] Proxmox VE installed.
- [x] Hostname configured as `pveLab`.
- [x] NVMe storage detected.
- [x] LVM storage configured.
- [ ] Installation ISO checksum verification documented.
- [ ] Network configuration documented.
- [ ] Time synchronization verified.
- [ ] Repository configuration reviewed.

## 3. Hardware Configuration

### CPU

| Property | Value |
|---|---|
| Processor | Intel Core i7-10700 |
| Physical Cores | 8 |
| Threads | 16 |

The available CPU resources will be shared between the virtual machines and containers.

### Memory

The host has approximately 31 GiB of RAM.

Memory allocation will prioritize application workloads while retaining sufficient resources for the Proxmox host.

### Storage

The host uses a Western Digital PC SN730 512 GB NVMe SSD.

Linux reports approximately 476.9 GiB of usable device capacity.

#### Current Storage Layout

| Storage | Type | Capacity | Purpose |
|---|---|---:|---|
| local | Directory | ~93.94 GiB | ISO images, backups, templates |
| local-lvm | LVM-thin | ~348.82 GiB | VM and container disks |

The LVM volume group also contains:

| Logical Volume | Capacity |
|---|---:|
| pve-root | 96 GiB |
| pve-swap | 8 GiB |
| pve-data | ~348.82 GiB |

Approximately 16 GiB remains unallocated in the volume group.

See [Homelab Architecture](../architecture.md) for additional storage details.

## 4. Network Configuration

The Proxmox host uses a static IP address outside the router's DHCP allocation range.

Actual IP addressing information is maintained in a private record and is not committed to this repository.

### Network Requirements

- Static management IP address.
- Correct default gateway.
- Working DNS resolution.
- Network connectivity to the router.
- Access to the Proxmox web management interface.

### Network Verification

The following commands can be used to inspect the host network configuration.

Display network interfaces:

```bash
ip -br addr
```

Display routing information:

```bash
ip route
```

Display DNS configuration:

```bash
cat /etc/resolv.conf
```

Test network connectivity:

```bash
ping -c 4 1.1.1.1
```

Test DNS resolution:

```bash
getent hosts deb.debian.org
```

### Network Configuration Status

- [x] Static IP documented privately.
- [x] Default gateway verified.
- [x] DNS resolution verified.
- [x] Proxmox web interface accessible.
- [ ] Network configuration backed up.

## 5. Proxmox Storage Configuration

The current Proxmox storage configuration is defined in:

`/etc/pve/storage.cfg`

Current configuration:

```text
dir: local
        path /var/lib/vz
        content iso,backup,vztmpl

lvmthin: local-lvm
        thinpool data
        vgname pve
        content rootdir,images
```

### Storage Responsibilities

**local**

Used for:

- ISO images.
- Container templates.
- The two most recent weekly guest backups.

**local-lvm**

Used for:

- Virtual machine disks.
- LXC container root filesystems.

Off-site backups are stored in Google Drive. See [ADR 0002](../decisions/0002-backup-strategy.md).

## 6. Host Maintenance

The Proxmox host should receive regular maintenance and security updates.

Maintenance procedures will include:

- Reviewing available system updates.
- Applying updates during planned maintenance windows.
- Reviewing Proxmox system logs.
- Monitoring storage utilization.
- Monitoring CPU and memory utilization.
- Checking backup completion and integrity.

Updates should be performed carefully to avoid interrupting running services.

## 7. Security

The hypervisor is the foundation of the homelab, so its security is particularly important.

Planned security practices include:

- Strong administrative credentials.
- Restricted access to the management interface.
- SSH access using keys where practical.
- Minimal exposure of management services.
- Regular security updates.
- Secure remote administration through Tailscale.
- Documented backup and recovery procedures.

Additional host hardening will be documented as it is implemented.

## 8. Backup Strategy

The current primary NVMe drive contains both the Proxmox operating system and guest storage.

Off-site backups protect against failure of this drive or the whole host. They are encrypted with restic and stored in Google Drive.

The backup strategy includes:

- Daily backups of application data and Proxmox host configuration (`/etc/pve`, `/etc/network/interfaces`).
- Weekly Proxmox backups of `dns`, `apps`, and `vault`, kept on `local` and copied to Google Drive.
- Documented and tested restoration procedures.

The `tmpl-debian` template is not backed up because it can be rebuilt.

## 9. Useful Administration Commands

Display Proxmox version:

```bash
pveversion -v
```

Display storage status:

```bash
pvesm status
```

Display block devices:

```bash
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
```

Display LVM physical volumes:

```bash
pvs
```

Display LVM volume groups:

```bash
vgs
```

Display logical volumes:

```bash
lvs -a
```

Display filesystem utilization:

```bash
df -h
```

## 10. Related Documentation

- [Homelab Architecture](../architecture.md)
- [DNS Host](../hosts/dns.md)
- [Applications Host](../hosts/apps.md)
- [Vault Host](../hosts/vault.md)
- [Security Documentation](../security/README.md)
- [Runbooks](../runbooks/README.md)
