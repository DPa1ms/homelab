# Baseline Hardening

**Applies to:** every Debian guest (VMs cloned from [tmpl-debian](../proxmox/vm-template.md) and LXC containers)
**Implemented by:** Ansible roles `common` and `docker` in `ansible/roles/`
**Phase:** 3 — VM template and Ansible baseline

Every guest receives the same security baseline from Ansible, so no host depends on hand-made configuration. This page lists each control, what it does, and why it is there.

## Controls

### Access

| Control | Implementation | Why |
|---|---|---|
| No root SSH | `PermitRootLogin no` | Administrators log in as a named user and use `sudo`, which leaves an audit trail |
| Key-only SSH | `PasswordAuthentication no`, `KbdInteractiveAuthentication no` | Removes password guessing as an attack path |
| Single allowed user | `AllowUsers dpa1ms` | Any other account, including ones added by packages, cannot log in over SSH |
| Fewer attempts per connection | `MaxAuthTries 3` | Slows brute-force attempts |
| No forwarding of X11 or SSH agent | `X11Forwarding no`, `AllowAgentForwarding no` | A compromised guest cannot use the administrator's agent or display |
| Detailed SSH logging | `LogLevel VERBOSE` | Records the key fingerprint used for each login |
| Brute-force banning | fail2ban `sshd` jail, systemd backend, 5 attempts, 1 hour ban | Blocks repeated failures automatically |

The SSH settings are written to `/etc/ssh/sshd_config.d/10-hardening.conf`. Ansible validates the file with `sshd -t` before installing it, so a mistake cannot take SSH down.

fail2ban uses the systemd journal because Debian 13 does not write `/var/log/auth.log` by default.

### Network

| Control | Implementation | Why |
|---|---|---|
| Host firewall | UFW: deny all incoming, allow all outgoing | Only explicitly allowed services are reachable |
| SSH restricted to management | UFW allows TCP 22 only from the addresses in `common_mgmt_networks` | Other LAN devices cannot reach SSH at all |
| Lockout protection | The role refuses to enable UFW if `common_mgmt_networks` is empty, and adds the SSH rule before the default deny | Prevents losing access through a configuration mistake |

The management addresses are set in the gitignored inventory, not in the repository.

### Updates and Time

| Control | Implementation | Why |
|---|---|---|
| Automatic updates | `unattended-upgrades` with Debian's default origins (stable point releases and security updates); no automatic reboot | Guests receive security fixes without waiting for manual patching |
| Time synchronization | `chrony` on VMs; LXC containers use the host's clock | Accurate time is required for logs, TOTP, and TLS certificates |
| Consistent timezone | Set by `common_timezone` to the same zone as `pveLab` | Log timestamps line up across hosts, and scheduled jobs such as backups run at local times |

Guests update automatically, unlike pveLab, because a guest can be restored or rebuilt quickly while the hypervisor cannot.

### Docker

| Control | Implementation | Why |
|---|---|---|
| Trusted package source | Docker's official apt repository with its signing key | Current, signed releases rather than older distribution packages |
| Log rotation | `json-file` driver, 10 MB per file, 3 files | Container logs cannot fill the disk |

### Operations

| Control | Implementation | Why |
|---|---|---|
| QEMU guest agent | Installed and running on VMs | Proxmox can see guest IP addresses and shut guests down cleanly |
| Idempotent configuration | Every task can be rerun safely | Running the playbook again only changes what has drifted |

## VMs and LXC Containers

The `common` role detects whether it is running on a full VM or an LXC container, and adjusts:

| Control | VMs | LXC containers | Reason |
|---|---|---|---|
| Firewall | UFW inside the guest | Proxmox container firewall | UFW generally does not work inside unprivileged containers |
| Time synchronization | `chrony` | Host clock | Containers share the host kernel and are not allowed to set the clock |
| QEMU guest agent | Installed | Not applicable | Containers are not QEMU virtual machines |
| SSH, fail2ban, unattended upgrades, timezone | Applied | Applied | Same baseline |

LXC containers have no cloud-init, so the administrative user is created from the host with `pct exec` before Ansible runs. The user gets the same SSH key and the same passwordless sudo as VM clones, through `/etc/sudoers.d/90-dpa1ms`.

The Proxmox container firewall only applies when the **Firewall** option is enabled on the container's network device (`firewall=1` on `net0`), in addition to the container's own firewall options. Without it, the rules are defined but never enforced. This was found during Phase 4 testing: a port scan from a non-admin device showed SSH and the web UI open until `firewall=1` was set.

## Accepted Risks

| Risk | Reason Accepted | Mitigation |
|---|---|---|
| Passwordless `sudo` for the administrative user | Cloud-init grants it on VMs, the bootstrap step grants it on LXC containers, and Ansible needs it to run unattended | Key-only SSH, `AllowUsers`, and UFW limit who can reach the account |
| `docker` group membership is equivalent to root | Needed to manage containers without `sudo` | Only the administrative user is in the group |
| Docker-published ports bypass UFW | Docker writes its own iptables rules ahead of UFW | Only Nginx Proxy Manager's 80 and 443 are published; applications use a shared Docker network; the Proxmox firewall filters outside the VM. See [Docker and the Firewall](docker-firewall.md). |

## Verification

The playbook was run twice against a fresh clone. The first run made 14 changes; the second made none, confirming the roles are idempotent.

| Run | ok | changed | failed |
|---|---:|---:|---:|
| First | 26 | 14 | 0 |
| Second | 23 | 0 | 0 |

To check a guest by hand:

```bash
sudo sshd -T | grep -Ei "permitrootlogin|passwordauthentication|allowusers"
sudo ufw status verbose
sudo fail2ban-client status sshd
timedatectl | grep -E "zone|synchronized"
docker run --rm hello-world
```

From a device outside the management addresses, `ssh dpa1ms@<guest-ip>` should time out.

## Running the Baseline

From the `ansible/` directory:

```bash
ansible-galaxy collection install -r requirements.yml
ansible-playbook playbooks/site.yml --limit <host>
```
