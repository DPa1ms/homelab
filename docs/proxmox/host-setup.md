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
- [x] Repository configuration reviewed (no-subscription repository enabled, enterprise repository disabled).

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
- The two most recent weekly guest backups, if Tier 2 is enabled.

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

## 7. Security and Hardening

The hypervisor is the foundation of the homelab, so it is hardened before any guests are built. The Lynis hardening index rose from 60 to 63; see [Lynis Audit: pveLab](../security/lynis-pvelab-before-after.md) for every finding and how it was handled.

### Administrative Accounts

| Account | Type | Purpose | Authentication |
|---|---|---|---|
| `dpa1ms@pam` | Linux account (PAM realm) with sudo | Daily web UI and SSH administration (Administrator role) | Password + TOTP (web UI); SSH key; sudo password |
| `root@pam` | Linux root | Emergency and console access only | Password + TOTP (web UI); SSH limited to cluster node keys |

TOTP recovery keys are stored in the password manager.

One account, `dpa1ms`, is used for both the web UI and SSH. Because it is in the PAM realm, Proxmox authenticates it against the Linux account, so there is a single password plus TOTP. The workstation's SSH key is installed only for `dpa1ms` and has been removed from root's authorized keys. Root SSH is used only by cluster nodes, and all interactive administration goes through `dpa1ms` and `sudo`.

### SSH

Configured in `/etc/ssh/sshd_config.d/10-hardening.conf`:

```text
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin prohibit-password
```

Root login is limited to keys rather than disabled, because Proxmox cluster nodes use root SSH to communicate.

### Firewall

The datacenter firewall is enabled with a default `DROP` input policy.

| Rule | Protocol / Port | Source | Purpose |
|---|---|---|---|
| ACCEPT | TCP 8006 | Admin IP set | Proxmox web UI |
| ACCEPT | TCP 22 (SSH) | Admin IP set | Administrative SSH |
| Built-in | TCP 8006, 22 | `management` IP set | Replaces Proxmox's default local-network allowance |
| ACCEPT | Cluster traffic | Cluster IP set | Communication with cluster peers |
| ACCEPT | ICMP (ping) | LAN IP set | Reachability checks |
| ACCEPT | TCP 8006 | `monitor` IP set | Uptime Kuma's Proxmox UI check from `mon`. SSH is not opened |

Proxmox automatically allows the web UI and SSH from the detected local network unless an IP set named `management` is defined. The `management` IP set contains only the admin addresses, which replaces that default. A port scan from a non-admin LAN device confirmed ports 22 and 8006 are filtered:

```bash
nmap -Pn -p 22,8006 <pveLab-ip>
```

The workstation's IP address is reserved in the router's DHCP settings so that management access is not lost if it changes.

#### IP Sets

The datacenter firewall defines IP sets that the host and guest firewalls use as rule sources:

| IP set | Members | Used by |
|---|---|---|
| `admin` | Admin workstation | SSH and web UIs on every host |
| `management` | Admin workstation | Replaces Proxmox's default local-network access to `pveLab` |
| `lan` | The LAN range | Ping, and the applications on `apps` |
| `monitor` | `mon` | Uptime Kuma's Proxmox UI check |
| `agents` | `dns`, `apps`, `vault`, `mon`, `pveLab` | Wazuh agent traffic to `siem` on 1514 and 1515 |

### Security Monitoring

`pveLab` runs a Wazuh agent that reports to `siem`. It collects the host's journal (logins, `sudo`, Proxmox services), watches `/etc/pve` and the usual system directories for changes in real time, and is scored against the CIS Debian 13 benchmark (44% baseline). Agent traffic is outbound only, so no inbound rule was added to the host. Runs of `siem.yml` that include it need `-K`. See [Security Monitoring with Wazuh](../security/wazuh.md).

### Updates

Updates are applied manually during a maintenance window rather than automatically, to avoid unplanned reboots of every guest.

### Planned Improvements

The low-risk Lynis suggestions listed under [Planned Quick Wins](../security/lynis-pvelab-before-after.md#planned-quick-wins) will be applied in Phase 9, followed by a third Lynis scan to measure the result.

## 8. Backup Strategy

The current primary NVMe drive contains both the Proxmox operating system and guest storage.

Off-site backups protect against failure of this drive or the whole host. They are encrypted with restic and stored in Google Drive.

The backup strategy includes:

- Daily backups of application data and Proxmox host configuration (`/etc/pve`, `/etc/network/interfaces`, `/etc/hosts`, `/etc/ssh/sshd_config.d`) at 03:00.
- A weekly `restic prune` and `restic check --read-data-subset=5%` for the whole repository, run from `pveLab` on Sundays at 04:00.
- Optional weekly Proxmox backups of `dns`, `apps`, and `vault` (Tier 2, not yet enabled).
- Documented and tested restoration procedures; see [Restore From Backup](../runbooks/restore-from-backup.md).

`pveLab` is in the Ansible inventory only for backups. It is in the `proxmox` group, which the guest baseline play excludes, and playbook runs that include it need `-K` because its `sudo` asks for a password.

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
- [Monitoring Host](../hosts/mon.md)
- [SIEM Host](../hosts/siem.md)
- [Security Documentation](../security/README.md)
- [Runbooks](../runbooks/README.md)
