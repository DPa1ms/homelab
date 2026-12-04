# siem

**Status:** Built
**Built in:** Phase 8

## Purpose

Runs Wazuh, the lab's SIEM: it collects security events from every host, checks file integrity, finds vulnerable packages, and scores each host against the CIS Debian 13 benchmark. It runs on its own VM so the indexer's memory and disk needs never compete with the applications. The design is recorded in [ADR 0005](../decisions/0005-siem-with-wazuh.md); how it is used is in [Security Monitoring with Wazuh](../security/wazuh.md).

## Specifications

| Property | Value |
|---|---|
| Type | VM, VMID 205, full clone of `tmpl-debian` |
| OS | Debian 13 |
| vCPU | 4 |
| RAM | 8 GB (indexer Java heap 4 GB) |
| Disk | 80 GB on `local-lvm` |
| Network | Static IPv4 in the lab range on `vmbr0`, VM firewall enabled on `net0` |
| Start at boot / order | Yes / 4, before `mon` so Uptime Kuma starts last |

## Services

| Service | Port | Exposed to | Notes |
|---|---|---|---|
| Wazuh dashboard | 443 TCP | Admin workstation and `apps` | Reached through `https://wazuh.lab.<domain>` (admin access list), or directly as a fallback |
| Wazuh manager (agent events) | 1514 TCP | `agents` IP set | Every host's agent connects here |
| Wazuh manager (enrolment) | 1515 TCP | `agents` IP set | Password-protected enrolment |
| Wazuh indexer | 9200 TCP | Localhost only | Listens on `127.0.0.1` |
| Wazuh server API | 55000 TCP | Nobody | Listens on all interfaces, but both firewalls drop it. The dashboard uses it over localhost |
| SSH | 22 TCP | Admin IP set only | Key-only, `dpa1ms` only |

## Firewall Rules

Wazuh does not run in Docker on this host, so both firewall layers apply.

**Proxmox VM firewall** (outside the VM, input policy `DROP`):

| Direction | Port / protocol | Source | Reason |
|---|---|---|---|
| IN | 1514, 1515 TCP | `agents` IP set | Agent events and enrolment |
| IN | 443 TCP | `admin` IP set | Dashboard, direct fallback |
| IN | 443 TCP | `apps` | Nginx Proxy Manager serves `wazuh.lab` |
| IN | 22 TCP | `admin` IP set | Administrative SSH |
| IN | Ping macro | `lan` IP set | Reachability checks |

The `agents` IP set holds `dns`, `apps`, `vault`, `mon`, and `pveLab`. `mon` is in it as an agent, which also lets Kuma's TCP check reach port 1514.

**UFW** (inside the VM): the `common` role's SSH rule, plus rules from the `wazuh_server` role that allow 1514 and 1515 from each host in the `wazuh_agents` inventory group, and 443 from the management networks and `apps`. The addresses come from the inventory.

A scan from a non-admin LAN device shows every port filtered, including 55000:

```bash
nmap -Pn -p 22,443,1514,1515,9200,55000 <siem-ip>
```

## Configuration

### Installation

1. **VM:** full clone of `tmpl-debian` with the specifications above; firewall enabled on `net0` before the first boot.
2. **Baseline:** `ansible-playbook playbooks/site.yml --limit siem` applies the `common` role and the `restic_backup` role.
3. **Wazuh:** `ansible-playbook playbooks/siem.yml -K` (the `-K` is for `pveLab`'s agent). The playbook has three plays:

| Play | Hosts | What it does |
|---|---|---|
| Certificates | `siem`, run on the admin workstation | Generates the root CA and node certificates into `~/Projects/homelab-private/wazuh-certs/`, outside the repository |
| Server | `siem` | Wazuh's roles install the indexer, manager, Filebeat, and dashboard; the lab's `wazuh_server` role adds the firewall rules, the ntfy integration, the shared agent configuration, the API passwords, and the retention policy |
| Agents | `wazuh_agents` | Installs `auditd` on VMs and `python3-docker` on Docker hosts, then Wazuh's agent role installs and enrols the agent |

Wazuh's roles come from the `ansible/vendor/wazuh-ansible` git submodule, pinned to `v4.14.11`. A second run changes only "Add Wazuh repositories" on each agent; see [Known Issues](#known-issues).

### Where the Configuration Lives

| What | In the repository | On `siem` |
|---|---|---|
| Server settings | `ansible/inventory/group_vars/wazuh/wazuh.yml` | `/var/ossec/etc/ossec.conf` |
| Agent settings | `ansible/inventory/group_vars/wazuh_agents/wazuh.yml` | Each agent's `/var/ossec/etc/ossec.conf` |
| Shared agent settings (Docker listener) | `ansible/roles/wazuh_server/templates/agent.conf.j2` | `/var/ossec/etc/shared/default/agent.conf` |
| Local rules | `hosts/siem/wazuh/rules/homelab_rules.xml` | `/var/ossec/etc/rules/` |
| ntfy integration | `ansible/roles/wazuh_server/files/custom-ntfy*` | `/var/ossec/integrations/` |
| Passwords | `ansible/inventory/group_vars/all/wazuh_secrets.yml`, encrypted | — |
| Certificates | Not in the repository | `~/Projects/homelab-private/wazuh-certs/` on the workstation |

### Hardening

- Every default password is replaced from Ansible Vault: the indexer `admin` user (the dashboard login), `kibanaserver`, and the API users `wazuh` and `wazuh-wui`. The default API credentials return 401.
- Agents need the enrolment password to register.
- The indexer listens on localhost only. The API is unreachable from the network.
- Active response is disabled; CrowdSec does the blocking on `apps`.
- The `wazuh.lab` proxy host uses the `admin-only` access list and connects to the dashboard over HTTPS.

### Alert Retention

An index state management policy, `wazuh-alerts-retention`, deletes `wazuh-alerts-*` indices after 30 days. Archives (every event, not only alerts) are disabled. The `wazuh_server` role creates the policy and applies it to existing indices.

## Monitoring

| Check | Type | Expected |
|---|---|---|
| `siem` host | Ping | Up |
| `https://wazuh.lab.<domain>` | HTTPS | **403**: `mon` is not on the admin access list, so this proves the proxy is up and the restriction holds |
| Agent listener | TCP 1514 | Open |

Phone alerts: Wazuh sends alerts of level 10 and above to ntfy. See [Security Monitoring with Wazuh](../security/wazuh.md#alerts).

## Backup

| Tier | What | Schedule |
|---|---|---|
| Tier 1 | `/var/ossec/etc` (rules, settings, agent registrations and keys) | Daily at 02:10 |
| Tier 2 | None | The VM is rebuilt with Ansible |

Alert history is not backed up and is lost on a rebuild, which is accepted ([ADR 0005, Decision 11](../decisions/0005-siem-with-wazuh.md#decision-11-backups)).

## Restore

1. Clone `tmpl-debian`, configure the VM as above, and run `site.yml --limit siem`.
2. Run `ansible-playbook playbooks/siem.yml -K`. The certificates in `~/Projects/homelab-private/wazuh-certs/` are reused, so they must not be regenerated.
3. Stop `wazuh-manager`, restore `/var/ossec/etc` from the latest backup, and start it again, so existing agents reconnect with their keys. See [Restore From Backup](../runbooks/restore-from-backup.md).
4. If the restore is skipped, the agents re-enrol on the next `siem.yml` run.

**Last tested:** Not yet drilled.

## Verification

| Check | Result |
|---|---|
| Dashboard login with the vaulted password | Works |
| Default API credentials | Rejected (401) |
| All five agents | Active |
| Listening ports | Indexer on `127.0.0.1:9200`; API on `*:55000`, filtered by both firewalls |
| `nmap` from a non-admin device | All ports filtered |
| `https://wazuh.lab.<domain>` from a non-admin device | `403 Forbidden` |
| Retention policy | Attached to the alert indices |
| Level 10 alert (fake SSH brute force on `dns`) | Reached the phone through ntfy |
| File integrity test | Who-data on `apps`, what-only on `dns`, as designed |
| LXC rootcheck alerts | None after the local rule |
| `siem.yml` second run | Only the expected "Add Wazuh repositories" changes |

## Known Issues

- **The agent role reports a change on every run.** Wazuh's agent role adds the Wazuh apt repository, installs the agent, then removes the repository so normal upgrades do not move the agent's version. The next run adds it again, so "Add Wazuh repositories" shows `changed` on every agent. It is harmless and is not a real configuration drift.
- **ntfy integration and TLS.** Wazuh's bundled Python does not use Debian's certificate store, so the first version of the integration failed with `CERTIFICATE_VERIFY_FAILED`. The script now loads `/etc/ssl/certs/ca-certificates.crt` explicitly. See [Security Monitoring with Wazuh](../security/wazuh.md#problems-found-during-setup).
- **No apt hold.** The Wazuh packages are not held. Debian's unattended upgrades install only Debian security updates, not packages from the Wazuh repository, so Wazuh upgrades only when the pinned version is changed and `siem.yml` is rerun. On agents the Wazuh repository is also removed after installation.
- **Wazuh 5.0.** A planned rebuild, not an upgrade; see [ADR 0005, Decision 1](../decisions/0005-siem-with-wazuh.md#decision-1-wazuh-41411-pinned).
