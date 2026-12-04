# Security Monitoring with Wazuh

**Applies to:** every host, with the server on `siem`
**Phase:** 8, Part 2

## Goal

Collect security events from every host in one place, detect changes to important files and vulnerable packages, measure each host against a hardening benchmark, and send only the events that need action to a phone. Design decisions are in [ADR 0005](../decisions/0005-siem-with-wazuh.md); the server is documented in [siem](../hosts/siem.md).

## Setup

- **Wazuh 4.14.11**, all-in-one (indexer, manager, dashboard) on its own VM, deployed entirely with Ansible using Wazuh's own roles from a pinned git submodule.
- **Agents on every host:** `dns`, `apps`, `vault`, `mon`, and the Proxmox host `pveLab`.
- **Secrets stay out of the repository:** every default password is replaced from Ansible Vault, and the certificate keys are generated on the admin workstation in a private folder outside the repository.
- **Least privilege on the network:** agents reach only 1514 and 1515, the dashboard is reachable only from the admin workstation and the reverse proxy, and the API is not reachable from the network at all.

| Capability | How it is configured |
|---|---|
| Log collection | The systemd journal (Debian 13 has no `/var/log/auth.log`) and `dpkg.log` |
| File integrity monitoring | `/etc`, `/usr/bin`, `/usr/sbin`, `/bin`, `/sbin`, `/boot`; real-time or who-data for `/etc/ssh` and `/etc/sudoers.d`; compose files under `/opt/stacks`; `/etc/pve` on `pveLab` |
| Who-data (who made a change) | VMs only, through `auditd`. LXC containers cannot run `auditd`, so `dns` and `mon` use real-time monitoring |
| Vulnerability detection | Enabled for every agent |
| Configuration assessment | Wazuh's `cis_debian13` policy on every host |
| Docker events | On `apps`, `vault`, and `mon`, pushed from the manager's shared agent configuration |
| Retention | Alert indices deleted after 30 days; archives off |
| Active response | Off. Wazuh detects and reports; CrowdSec blocks |

## Alerts

Only alerts of **level 10 or higher** reach the phone, through a small custom integration (`custom-ntfy`) that posts to the same ntfy topic as Uptime Kuma, healthchecks.io, and CrowdSec. Level 12 and above are sent as urgent. Everything below level 10 stays in the dashboard.

The path was tested with fake SSH failures on `dns` (`logger -t sshd` lines), which raised rule 5712 (SSH brute force, level 10) and reached the phone.

## File Integrity: Who-Data on VMs, What-Only in LXCs

The same file was added and deleted in `/etc/ssh/sshd_config.d/` on `apps` (a VM) and on `dns` (an LXC container).

![FIM events for the same test file on apps and dns](../assets/images/wazuh/fim-whodata-apps-dns.png)

| Host | Mode | What the alert shows |
|---|---|---|
| `apps` | Who-data (`auditd`) | The file, the change, **and** who made it: logged in as `dpa1ms`, acting as `root` through `sudo` |
| `dns` | Real-time | The file and the change only; the user fields are empty |

Who-data turns "a file changed" into "this person changed it", which is what an investigation needs. The LXC gap is a known platform limit, recorded in ADR 0005, not a misconfiguration.

## CIS Benchmark Baseline

Wazuh's `cis_debian13` assessment, Dec 4, 2026, before any CIS-specific hardening:

| Host | Type | Passed | Failed | Score |
|---|---|---:|---:|---:|
| `pveLab` | Proxmox host | 83 | 104 | 44% |
| `dns` | LXC | 83 | 95 | 46% |
| `apps` | VM | 88 | 106 | 45% |
| `vault` | VM | 89 | 105 | 45% |
| `mon` | LXC | 83 | 99 | 45% |
| `siem` | VM (Wazuh manager) | 84 | 102 | 45% |

About 45% is typical for an untuned Debian install. Many CIS checks assume a dedicated server build (separate partitions for `/tmp`, `/var`, and `/var/log`, AIDE, a strict `auditd` rule set, and a locked-down boot loader) that does not suit every host here, especially the LXC containers and the hypervisor. The scores are the baseline; Phase 9's hardening quick wins will be measured against them, the same way the [Lynis audit](lynis-pvelab-before-after.md) measures `pveLab`.

`siem` does not appear in the dashboard's agent list, because the manager reports as agent `000`, which the 4.x dashboard hides. Its score is read through the API (`GET /sca/000` in the dashboard's Dev Tools).

## Problems Found During Setup

| Problem | Cause | Fix |
|---|---|---|
| The API password task failed with 401 halfway through | Changing a user's password revokes that user's tokens, and the role was logged in as the user whose password it had just changed | Change `wazuh-wui` first, then `wazuh` |
| Alerts reached the dashboard but not the phone | Wazuh's bundled Python does not use Debian's certificate store, so the HTTPS call to ntfy.sh failed with `CERTIFICATE_VERIFY_FAILED` | The integration loads `/etc/ssl/certs/ca-certificates.crt` explicitly. Certificate checking stays on |
| Rootcheck flagged hidden files on `dns` and `mon` | LXC creates `/dev/.lxc/` and `/dev/.lxc-boot-id` inside every container | Local rule 100100 lowers rootcheck alerts (rule 510) that match `/dev/.lxc` to level 0. The first version matched only `/dev/.lxc/` and missed the boot ID file |
| "Add Wazuh repositories" changes on every run | Wazuh's agent role removes its apt repository after installing | Accepted and documented; not a real drift |

## Evidence

| Test | Result |
|---|---|
| Five agents enrolled with the enrolment password | All active |
| Default API credentials | Rejected (401) |
| `nmap` of `siem` from a non-admin device | All ports filtered, including the API on 55000 |
| `wazuh.lab` from a non-admin device | 403; Uptime Kuma checks for the 403 |
| Fake SSH brute force on `dns` | Level 10 alert in the dashboard and on the phone |
| File added and deleted on `apps` and `dns` | Who-data on `apps`, what-only on `dns` |
| LXC rootcheck alerts after the rule fix | None |
| CIS assessment | A score for all six hosts (table above) |

## What I Learned

- **Infrastructure as code covers vendor tools too.** Using Wazuh's own Ansible roles from a pinned submodule made the SIEM rebuildable with one command, but the roles leave default passwords in place unless every one is set. Validation has to prove the defaults are gone, not assume it.
- **Order matters when rotating credentials through an API.** Changing a password revokes that account's sessions, including the one doing the change.
- **"Configured" is not "working".** The ntfy integration was configured correctly and Wazuh logged that it was enabled, yet no alert ever left the server. Only testing the whole path from a real alert to the phone found the TLS problem, and the integration's own log said exactly why.
- **Containers change what a SIEM can see.** LXC containers produce false rootkit alerts and cannot provide who-data. Both are platform limits, so they are filtered or documented rather than worked around.
- **A benchmark score is a starting point.** A 45% CIS score on a working, hardened lab says more about the benchmark's assumptions than about risk. What matters is knowing which failures are accepted and why, and tracking the ones worth fixing.
