# ADR 0005: Security Monitoring with Wazuh

**Date:** 12/04/26
**Status:** Accepted. Implemented Dec 2026 (Phase 8, Part 2)
**Decision:** Wazuh 4.14.11 all-in-one on a dedicated VM, deployed with Wazuh's own Ansible roles, with agents on every host

## Context

After Phase 8, Part 1, the lab knows when a service is down (Uptime Kuma) and blocks attacks against the reverse proxy (CrowdSec on `apps`). It does not collect security events from every host in one place, check file integrity, detect vulnerable packages, or measure hosts against a hardening benchmark.

The requirements are:

- Collect security events from every host, including the Proxmox host.
- Detect changes to important files, vulnerable packages, and departures from a hardening benchmark.
- Alert on serious events without flooding the phone.
- Stay reproducible from the repository, like the rest of the lab.
- Fit in the host's remaining resources and disk without filling up.

## Decision 1: Wazuh 4.14.11, Pinned

Wazuh 4.14.11 is the newest release of the stable 4.14 branch. The exact version is pinned (the `wazuh-ansible` tag `v4.14.11` and the matching packages), and agents always run the same version as the server.

Wazuh 5.0 was a release candidate at the time, with packages only in Wazuh's staging repository, so it was not used for security monitoring. Moving to 5.0 after its general release is a planned migration rather than a routine upgrade. 5.0 changes the manager's home directory (`/var/ossec` becomes `/var/wazuh-manager`), its configuration file, the index names, and removes `wazuh-integratord`, and its Ansible repository is restructured. The migration will rewrite `siem.yml`, the retention policy, the ntfy integration, and the backup path, and will be recorded in a later ADR.

## Decision 2: Deployed with Wazuh's Ansible Roles

The indexer, manager, and dashboard are installed by the roles in Wazuh's `wazuh-ansible` repository, not by the installation assistant script.

| | Installation assistant | Wazuh's Ansible roles (chosen) |
|---|---|---|
| Rebuild | Manual, from a runbook | One playbook |
| Upgrade | Manual upgrade guide | Move the pinned tag and rerun |
| Passwords | Generated randomly | Default `admin` / `changeme` unless set, so they are set from Ansible Vault |
| Certificate keys | Created on the server | Created on the admin workstation |
| Repository | Unchanged | Wazuh's repository added as a pinned git submodule |

The Ansible route keeps the whole lab reproducible from the repository, at the cost of a one-time setup (submodule, CI, passwords) and a rewrite when Wazuh 5.0's restructured Ansible repository is adopted. If the roles do not work on Debian 13, the fallback is the installation assistant on a fresh clone of the VM.

### How the Roles Are Used

| Item | Decision |
|---|---|
| Source | Git submodule at `ansible/vendor/wazuh-ansible`, pinned to tag `v4.14.11`. Wazuh's guide clones the same tag into `/etc/ansible/roles`; a submodule records the pinned version in the repository instead. Updates are deliberate commits |
| Playbook | `ansible/playbooks/siem.yml`, separate from `site.yml`. Its certificate play runs on the admin workstation, and it runs far less often than the guest playbook |
| Certificate keys | Generated into `~/Projects/homelab-private/wazuh-certs/` on the admin workstation, outside the repository, next to the Ansible Vault password. `.gitignore` also excludes certificate folders as a safety net |
| Passwords | Generated randomly, stored in Bitwarden, and passed to the roles from Ansible Vault. Verification includes confirming that `admin` / `changeme` is rejected |
| Agents | Installed and enrolled by Wazuh's agent role |
| Agent settings | Set per host from inventory variables (`group_vars/wazuh_agents/wazuh.yml`), so the VM, LXC, and `pveLab` differences live with the rest of the inventory. Settings that only the manager can push (the Docker listener) are in one shared `agent.conf` rendered by the `wazuh_server` role. See [Implementation Notes](#implementation-notes) |
| Linting | `ansible/vendor/` is excluded from ansible-lint, yamllint, and pre-commit. The lint workflow checks out the submodule so playbooks can find the roles |

## Decision 3: A Dedicated VM, `siem`

| Property | Value |
|---|---|
| Source | Full clone of `tmpl-debian` (Debian 13) |
| vCPU | 4 |
| RAM | 8 GB |
| Disk | 80 GB |

8 GB is the practical minimum for the indexer, manager, and dashboard together. The disk is larger than the planned 50 GB because a full disk is the most common way small Wazuh installations fail: the indexer stops accepting data. Host memory after `siem`: about 19 GB of 32 GB allocated to guests.

## Decision 4: Retention

- Alert indices are deleted after **30 days** by an index lifecycle policy, matching the backups' one-month window.
- Archives (a copy of every event, not only alerts) stay **disabled**.

## Decision 5: Agents on Every Host

Agents run on `dns`, `apps`, `vault`, `mon`, and `pveLab`. `pveLab` matters most: it is the hypervisor, and its logins, `/etc/pve` changes, vulnerabilities, and benchmark results are the most valuable signals. Runs that include it use `-K`, like the backups.

### LXC Limitations

- `auditd` cannot run inside an LXC container, so file integrity monitoring on `dns` and `mon` reports **what** changed but not **who** changed it ("who-data" works on the VMs only).
- Wazuh's rootkit check reports LXC's own files in `/dev` (`/dev/.lxc/` and `/dev/.lxc-boot-id`) as suspicious hidden files. A local rule in the repository (100100, child of rule 510) sets those alerts to level 0.

## Decision 6: What the Agents Watch

| Capability | Setting |
|---|---|
| Logs | The systemd journal (SSH, sudo, services). Debian 13 does not write `/var/log/auth.log` |
| File integrity monitoring | Wazuh's defaults, plus `/opt/stacks/*/docker-compose.yml`, `/etc/pve` on `pveLab`, and real-time monitoring of `/etc/ssh` and `/etc/sudoers.d`. Who-data on VMs only |
| Vulnerability detection | Enabled |
| Configuration assessment | Wazuh's built-in `cis_debian13` policy. This is the Phase 8 CIS benchmark |
| Docker events | On `apps`, `vault`, and `mon` |

## Decision 7: Network Access

| Port | Source | Purpose |
|---|---|---|
| 1514/tcp, 1515/tcp | Agent hosts only | Agent traffic and enrolment |
| 443/tcp | Admin workstation and `apps` | Dashboard, directly and through Nginx Proxy Manager |
| 22/tcp | Admin workstation | SSH |
| Ping | LAN | Uptime Kuma host check |

The dashboard follows the same pattern as Uptime Kuma: `wazuh.lab` through Nginx Proxy Manager with the `admin-only` access list for daily use, and direct access from the admin workstation as a fallback. Nginx Proxy Manager connects to the dashboard over HTTPS, because the dashboard serves its own certificate. Because Wazuh does not run in Docker on `siem`, UFW inside the VM applies and needs the same openings.

## Decision 8: Agent Enrolment Password

Agents enrol with a shared password, stored with Ansible Vault, so an unknown device on the LAN cannot register itself as an agent.

## Decision 9: Alerts to ntfy

Only alerts of **level 10 or higher** are sent to ntfy, through a small custom integration. Everything else stays in the dashboard.

## Decision 10: Active Response Disabled

Wazuh's automatic blocking stays off. CrowdSec already blocks on `apps`, and two systems blocking independently would make it unclear which one acted. Wazuh detects and reports; CrowdSec blocks. Revisited during the purple-team exercise.

## Decision 11: Backups

`siem` gets no full image backup; it is rebuilt with Ansible. Only `/var/ossec/etc` (rules, settings, agent keys) is backed up daily, so a rebuilt server keeps its agents' registrations. Alert history is lost on a rebuild, which is accepted.

## Decision 12: Monitoring `siem`

Uptime Kuma gets a `siem` group: a ping check, the dashboard through `wazuh.lab` expecting **403** (like the `npm.lab` check, this proves the proxy is up and the admin access list still applies), and a TCP check of port 1514 so a broken agent listener is noticed. `siem` has its own healthchecks.io check for its backup. `siem` starts before `mon` at boot, so Kuma starts last.

## Risks

| Risk | Mitigation |
|---|---|
| Migration to Wazuh 5.0 | Planned rebuild after 5.0's general release; the changes are listed under Decision 1 |
| Disk fills and the indexer stops accepting data | 80 GB disk, 30-day retention, archives off, Kuma alert if the dashboard fails |
| Default credentials left in place | Passwords set from Ansible Vault; validation confirms `admin` / `changeme` is rejected |
| Certificate private keys committed | Generated outside the repository; `.gitignore` safety net; gitleaks |
| Wazuh's roles fail on Debian 13 | Fall back to the installation assistant on a fresh clone |
| Alert fatigue | Only level 10 and above reach the phone; LXC false positives filtered |
| Memory pressure on the host | 19 of 32 GB allocated; checked after installation |

## Validation

This decision is complete when:

- Every agent shows as active in the dashboard.
- `admin` / `changeme` is rejected by the dashboard.
- The `cis_debian13` assessment has a score for every Debian host, recorded as the baseline.
- Changing a monitored file produces an integrity alert, with who-data on a VM.
- Repeated failed SSH logins produce an alert of level 10 or higher that reaches ntfy.
- No `/dev/.lxc` rootcheck alerts appear.
- A second run of `siem.yml` makes no changes, apart from the agent role's repository task (see [Implementation Notes](#implementation-notes)).

### Results (Dec 4, 2026)

| Check | Result |
|---|---|
| Agents | All five active |
| Default credentials | The dashboard accepts only the vaulted password; the default API credentials return 401 |
| CIS baseline | 44–46% on all six hosts; see [Security Monitoring with Wazuh](../security/wazuh.md#cis-benchmark-baseline) |
| File integrity | Who-data on `apps`; what-only on `dns`, as expected for an LXC |
| Level 10 alert to ntfy | Works, after the TLS fix below |
| LXC rootcheck alerts | None, after the rule fix below |
| Second run | Only "Add Wazuh repositories" on each agent |
| Network | `nmap` from a non-admin device shows every port filtered |

## Implementation Notes

Changes and findings from building it:

| Item | Planned | Implemented | Reason |
|---|---|---|---|
| Agent settings | Agent groups (`linux`, `lxc`, `pve`) with group `agent.conf` files | Inventory variables per host, plus one shared `agent.conf` for the Docker listener | Every agent already has an Ansible host entry, so the differences (who-data or real-time, `/etc/pve`, `/opt/stacks`) are plain conditionals in one file, and nothing has to be assigned to groups through the API |
| Package updates | — | No apt hold on Wazuh packages | Unattended upgrades install only Debian security updates, so Wazuh never upgrades unattended. A hold would add one more thing to remove before a deliberate upgrade |
| Wazuh API | — | Listens on 55000 on all interfaces | The manager role does not bind it to localhost. Both firewalls drop it; `nmap` confirms it is filtered |
| API password order | — | `wazuh-wui` changed before `wazuh` | Changing a password revokes that user's tokens, including the token the role was using |
| ntfy integration | — | Loads Debian's CA bundle explicitly | Wazuh's bundled Python does not use Debian's certificate store; the first alerts failed with `CERTIFICATE_VERIFY_FAILED` |
| LXC rule | Match `/dev/.lxc/proc` | Match `/dev/.lxc`, only under rule 510 | `/dev/.lxc-boot-id` sits next to the folder and was still alerting |
| Idempotency | No changes on a second run | "Add Wazuh repositories" changes on every agent | Wazuh's agent role removes its repository after installing, so it is added again each run. Harmless, and left as Wazuh ships it |
