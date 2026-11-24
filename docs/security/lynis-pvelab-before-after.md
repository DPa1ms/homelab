# Lynis Audit: pveLab Before and After Hardening

**Date:** 11/19/26
**Host:** pveLab (Proxmox VE hypervisor)
**Tool:** Lynis 3.1.4 (Debian package), `lynis audit system`
**Phase:** 2 — Proxmox host install and hardening

## Result

| Scan | Hardening Index | Warnings |
|---|---:|---:|
| Before hardening | 60 | — |
| After hardening | **63** | 3 |
| After Phase 9 quick wins | Pending | Pending |

The hardening index rose by 3 points. Several of the most important changes in this phase, such as two-factor authentication and firewall restrictions on the management interface, are not measured by Lynis, so the index understates the improvement.

## Changes Made Between Scans

| Control | Change |
|---|---|
| Package repositories | Switched from the enterprise repository to the no-subscription repository; all packages updated |
| Administrative accounts | Created a named Linux account, `dpa1ms`, with sudo, and added it to Proxmox in the PAM realm with the Administrator role, for both web UI and SSH administration |
| Two-factor authentication | TOTP enabled for `dpa1ms@pam` and `root@pam`; recovery keys stored in the password manager |
| SSH | Key-only authentication: `PasswordAuthentication no`, `KbdInteractiveAuthentication no`, `PermitRootLogin prohibit-password`; workstation key removed from root, so root SSH is limited to cluster nodes |
| Firewall | Datacenter firewall enabled with a default `DROP` input policy; web UI (8006) and SSH allowed only from the admin and `management` IP sets, confirmed with a port scan from a non-admin device; cluster traffic and LAN ping allowed |

## Findings Resolved

| Test ID | Finding | Resolution |
|---|---|---|
| SSH-7408 | `PermitRootLogin` not hardened | Set to `prohibit-password`; root can log in with a key only |
| LOGG-2190 | Deleted files still in use | No longer reported in the second scan |

## Remaining Warnings

| Test ID | Warning | Assessment |
|---|---|---|
| NETW-3015 | Promiscuous interface `eno1` | **Expected.** `eno1` is the bridge port for `vmbr0`, which must pass traffic for guest MAC addresses. |
| NETW-2705 | Fewer than 2 responsive nameservers | **Planned fix.** Add a secondary nameserver. After Phase 4, point the host at `dns` with a public fallback. |
| MAIL-8818 | SMTP banner discloses software name | **Planned fix.** Set a neutral `smtpd_banner` in Postfix, which Proxmox uses for notifications. |

## Remaining Suggestions

### Planned Quick Wins

These changes are low risk and will be applied in Phase 9 (final hardening), followed by a third Lynis scan. The result will be added to this page.

| Test ID | Suggestion | Planned Action |
|---|---|---|
| SSH-7408 | Additional SSH options | Set `MaxAuthTries 3`, `X11Forwarding no`, `AllowAgentForwarding no`, `LogLevel VERBOSE` |
| DEB-0280 | Install `libpam-tmpdir` | Install |
| DEB-0831 | Install `needrestart` | Install to identify services needing restart after updates |
| PKGS-7346 | Purge removed packages | Purge the 3 leftover package configurations |
| PKGS-7370 | Install `debsums` | Install for package integrity verification |
| PKGS-7394 | Install `apt-show-versions` | Install for patch management |
| NETW-3200 | Unused protocols (dccp, sctp, rds, tipc) | Blacklist the kernel modules |
| BANN-7126, BANN-7130 | Legal banners | Add an authorized-use banner to `/etc/issue` and `/etc/issue.net` |
| FILE-7524 | File permissions | Review the files listed in the Lynis log |

### Covered by Later Phases

| Test ID | Suggestion | Phase |
|---|---|---|
| DEB-0880 | Install fail2ban | Phase 3 (Ansible `common` role for guests); host coverage reviewed then |
| ACCT-9628 | Enable auditd | Phase 8 (Wazuh) |
| FINT-4350 | File integrity monitoring | Phase 8 (Wazuh) |
| HRDN-7230 | Malware scanner | Phase 8 (Wazuh) |
| LOGG-2154 | External logging host | Phase 8 (Wazuh) |
| ACCT-9622, ACCT-9626 | Process accounting and sysstat | Phase 8 (monitoring) |
| KRNL-6000 | sysctl values differ from profile | Phase 8 (CIS benchmark scan) |
| BOOT-5264 | Harden systemd services | Phase 8 (CIS benchmark scan) |

### Accepted

| Test ID | Suggestion | Reason |
|---|---|---|
| PKGS-7420 | Automatic upgrades | Hypervisor updates are applied manually during a maintenance window to avoid unplanned reboots of every guest |
| FILE-6310 | Separate `/home` and `/var` partitions | The single-disk LVM layout is the Proxmox default; repartitioning would require a reinstall for little benefit |
| BOOT-5122 | GRUB password | The host is physically secured at home, and console access must stay simple for recovery |
| USB-1000, STRG-1846 | Disable USB and FireWire storage | USB media is needed for installation and recovery; physical access risk is low |
| AUTH-9282, AUTH-9286 | Password expiry and aging | Access uses SSH keys and TOTP; forced periodic password changes are not used |
| AUTH-9230, AUTH-9262, AUTH-9328 | Password hashing rounds, strength module, stricter umask | Only two local accounts exist, with generated passwords; defaults retained |
| DEB-0810 | Install `apt-listbugs` | Adds interactive prompts to every upgrade |
| HRDN-7222 | Restrict compilers | Low risk on a host with no untrusted users |
| KRNL-5788 | `/vmlinuz` missing | Proxmox kernels use their own naming; not a defect |

### Informational

BOOT-5180, AUTH-9284, FIRE-4513 and TOOL-5002 require no change. The Proxmox firewall service manages the iptables rules, and locked accounts are system accounts.

The Lynis release check (LYNIS) notes that the Debian package is more than four months old. Both scans used the same version so the results are comparable.

## Reproducing the Scan

```bash
apt install lynis
lynis audit system | tee /root/lynis-<label>.txt
cp /var/log/lynis-report.dat /root/lynis-<label>.dat
grep -E '^(lynis_version|hardening_index)' /root/lynis-<label>.dat
```

Raw reports are stored privately and not committed, because they contain IP addresses and hostnames.
