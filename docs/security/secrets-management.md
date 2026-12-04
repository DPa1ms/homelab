# Secrets Management

**Applies to:** the whole homelab
**Introduced in:** Phase 6

Every secret has exactly one authoritative home, and none of them is stored in plain text in the repository. Secrets that Ansible needs are committed only as Ansible Vault ciphertext, and the key that decrypts them lives outside the repository.

## Where Each Secret Lives

| Secret | Stored in | Used by | Notes |
|---|---|---|---|
| Ansible Vault password | `~/Projects/homelab-private/.vault-pass` on the admin workstation; copy in Bitwarden cloud | Ansible | Never in the repository or Vaultwarden |
| Wazuh certificate keys | `~/Projects/homelab-private/wazuh-certs/` on the admin workstation | `siem.yml` (Wazuh's roles) | Root CA and node keys for the indexer, manager and dashboard. Moving or regenerating them breaks trust between the components |
| Wazuh passwords (indexer admin, dashboard, API users, agent enrolment) | Bitwarden cloud; `group_vars/all/wazuh_secrets.yml`, encrypted | `siem.yml` | The indexer `admin` user is the dashboard login |
| Tailscale auth keys | `host_vars/vault/secrets.yml` and `host_vars/mon/secrets.yml`, encrypted | `tailscale` role | One-time and tagged (`tag:server` or `tag:monitor`); revoked automatically after use |
| Cloudflare API token | Nginx Proxy Manager data on `apps` | Certificate renewal | Limited to `Zone:DNS:Edit` on one zone; entered only in the web UI |
| Vaultwarden master password | Bitwarden cloud | Vaultwarden | Stays in Bitwarden cloud, because it is needed to restore Vaultwarden |
| Restic repository password | Bitwarden cloud and on paper; `group_vars/backup_hosts/secrets.yml`, encrypted | `restic_backup` role | Must never live only in Vaultwarden; losing it makes every backup unreadable |
| Google Drive token (rclone) | `group_vars/backup_hosts/secrets.yml`, encrypted; the workstation's own rclone config | `restic_backup` role | `drive.file` scope: sees only files rclone created |
| healthchecks.io ping URLs | `host_vars/<host>/secrets.yml`, encrypted | Backup alerts and the `mon` heartbeat | Anyone with a URL could report a false success |
| ntfy topic name | Bitwarden cloud; `host_vars/apps/secrets.yml` (CrowdSec) and `group_vars/all/wazuh_secrets.yml` (Wazuh), encrypted; entered in Uptime Kuma and healthchecks.io | All phone alerts | On ntfy.sh a topic has no password: anyone who knows the name can read and send alerts |
| CrowdSec Console enrolment key | Not stored | Enrolling `apps` once | One-time; used directly on the host |
| Web UI logins (Proxmox, AdGuard Home, Nginx Proxy Manager, Actual Budget, Uptime Kuma, Wazuh, CrowdSec Console, healthchecks.io) | Bitwarden cloud | Administration | Two-factor authentication where supported |
| TOTP recovery keys | Bitwarden cloud | Account recovery | — |
| SSH private key | Admin workstation `~/.ssh/` | All hosts | Never copied to servers |

Bitwarden cloud was the bootstrap store until Vaultwarden had working, tested backups. Since Phase 7, day-to-day credentials can move into Vaultwarden, but the secrets needed to *restore* Vaultwarden stay outside it: the Ansible Vault password, the restic password, and the Vaultwarden master password.

## Ansible Vault

### The Vault Password

The vault password is a random 32-byte value stored with mode `0600` in a private directory outside the repository:

```bash
openssl rand -base64 32 > ~/Projects/homelab-private/.vault-pass
chmod 600 ~/Projects/homelab-private/.vault-pass
```

Ansible finds it through an environment variable set in the shell profile:

```bash
export ANSIBLE_VAULT_PASSWORD_FILE=~/Projects/homelab-private/.vault-pass
```

It is deliberately **not** set in `ansible.cfg`. CI reads `ansible.cfg` as well, and would fail looking for a file that exists only on the workstation.

### Encrypting a Value

Individual values are encrypted, rather than whole files:

```bash
cd ansible
{ echo '---'; ansible-vault encrypt_string --stdin-name tailscale_auth_key; } \
  > inventory/host_vars/vault/secrets.yml
```

The secret is pasted at the prompt and ended with Ctrl-D, so it never appears in shell history. The result is a normal YAML file containing one `!vault`-tagged value. Encrypting values instead of whole files keeps the files valid YAML, so yamllint and the `check-yaml` pre-commit hook still pass.

Ansible decrypts vaulted values only when a task uses them. Hosts that do not use a secret, and CI, never need the vault password.

### Using Secrets Safely in Tasks

Tasks that pass a secret on the command line use `no_log: true`, so the value never appears in Ansible's output. The `tailscale up` task is an example.

## Configuration That Is Private but Not Secret

Some values are not secrets but should not be published, such as real IP addresses and the tailnet name. These live in the gitignored inventory, `ansible/inventory/hosts.yml`. The repository contains `hosts.yml.example` with documentation addresses (`192.0.2.x`) instead.

Application `.env` files are never committed. Each stack that needs one has a `.env.j2` template beside its compose file. Ansible renders it on the server from inventory values, with mode `0600`.

## Repository Protections

| Control | Purpose |
|---|---|
| `.gitignore` | Excludes `hosts.yml`, `.env`, `rclone.conf`, restic password files, and Wazuh certificate folders |
| Gitleaks pre-commit hook | Blocks commits that contain likely secrets |
| Gitleaks in CI | Scans every push |
| Full-history scan (Phase 9) | Checks all past commits before the repository is made public |

## Rotation

| Secret | When to rotate | How |
|---|---|---|
| Cloudflare API token | Suspected leak, or yearly | [Certificate Renewal](../runbooks/certificate-renewal.md#4-replace-the-cloudflare-api-token) |
| Tailscale auth key | Each rebuild | Generate a new one-time key and re-encrypt `secrets.yml` |
| Google Drive token | Suspected leak | Revoke rclone's access in the Google account's security settings, re-authorise rclone, re-encrypt the token, delete `/etc/restic/rclone.conf` on each host, and rerun the playbook |
| Restic repository password | Suspected leak | `sudo hrestic key add`, then `sudo hrestic key remove <old id>`; update Bitwarden, the paper copy, and the encrypted value |
| Ansible Vault password | Suspected leak | Generate a new password, re-encrypt each value with `ansible-vault encrypt_string`, and update the Bitwarden copy |
| Web UI passwords | Suspected leak | Change in the application and in Bitwarden |
| Wazuh passwords | Suspected leak | Not yet tested. API users (`wazuh`, `wazuh-wui`): change the password in the dashboard first, because the role only replaces the default password, then re-encrypt the new value and rerun `siem.yml` (the dashboard stores the `wazuh-wui` password). Indexer and enrolment passwords: re-encrypt the new value in `wazuh_secrets.yml` and rerun `siem.yml`. Update Bitwarden either way |
| ntfy topic | Suspected leak, or spam alerts | Generate a new topic name, update Bitwarden, the encrypted `crowdsec_ntfy_topic` and `wazuh_ntfy_topic`, Uptime Kuma, healthchecks.io, and the phone subscription, then rerun the playbook for `apps` and `siem.yml` |
