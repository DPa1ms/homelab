# vault

**Status:** Built
**Built in:** Phase 6

## Purpose

Runs Vaultwarden for self-hosted password management. It is isolated on its own VM with no LAN or internet exposure: Vaultwarden listens on localhost only, and Tailscale is the only way in, with HTTPS from Tailscale's own certificates.

## Specifications

| Property | Value |
|---|---|
| VMID | 203 |
| Type | VM (full clone of `tmpl-debian`) |
| OS | Debian 13 |
| vCPU | 2 |
| RAM | 2 GB |
| Disk | 16 GB |
| Network | Static IPv4 on `vmbr0` (`/16`), Proxmox firewall enabled on `net0`; Tailscale (`tag:server`) |
| DNS | `dns` (AdGuard Home) |
| Start at boot / order | Yes / 3 |

## Services

| Service | Port | Exposed to | Notes |
|---|---|---|---|
| Vaultwarden | 8080 TCP | Localhost only | Bound to `127.0.0.1`; never reachable from the LAN |
| Tailscale Serve (HTTPS) | 443 TCP | Tailnet only | Listens on the Tailscale addresses and proxies to `127.0.0.1:8080` |
| Tailscale (WireGuard) | 41641 UDP | LAN | Lets devices on the home network connect directly instead of through Tailscale's relays |
| SSH | 22 TCP | Admin IP set only | Key-only, `dpa1ms` only |

Vaultwarden is reached at `https://vault.<tailnet>.ts.net` from devices signed in to the tailnet.

## Firewall Rules

**Proxmox VM firewall** (outside the VM, input policy `DROP`):

| Direction | Port / protocol | Source | Reason |
|---|---|---|---|
| IN | 41641 UDP | `lan` IP set | Direct Tailscale connections from home devices |
| IN | Ping macro | `lan` IP set | Reachability checks |
| IN | 22 TCP | `admin` IP set | Administrative SSH |

No HTTP or HTTPS rule exists. Tailscale traffic arrives inside its encrypted tunnel, so Vaultwarden needs no LAN-facing port.

**UFW** (inside the VM):

| Rule | Source | Reason |
|---|---|---|
| 22 TCP | Management address | SSH |
| 443 TCP on `tailscale0` | Tailnet | Vaultwarden over Tailscale Serve |
| 41641 UDP | Any | Direct Tailscale connections |

### Tailscale Access Policy

The tailnet policy limits what can reach `vault`, independently of the host firewalls. A copy is kept in `hosts/vault/tailscale-policy.hujson.example`. It uses only autogroups, so it contains no email addresses or device names.

| Source | Destination | Allowed |
|---|---|---|
| Your devices (`autogroup:member`) | Servers (`tag:server`) | TCP 443 only |
| Your devices | Your other devices (`autogroup:self`) | All ports |
| Monitoring (`tag:monitor`, the `mon` host) | Servers (`tag:server`) | TCP 443 only |
| Servers (`tag:server`) | Anything | Nothing |

Only tailnet admins can apply `tag:server` or `tag:monitor` to a device. The separate `tag:monitor` lets Uptime Kuma check Vaultwarden over the same path phones use, without giving servers access to each other. Because `vault` is tagged, it belongs to no user, and its node key does not expire.

## Configuration

### Deployment

1. **VM:** full clone of `tmpl-debian`, with `firewall=1` set on `net0` before first boot.
2. **Tailscale:** a one-time, tagged auth key with a one-day expiry was generated in the admin console and stored encrypted with Ansible Vault. See [Secrets Management](../security/secrets-management.md).
3. **Ansible:** `ansible-playbook playbooks/site.yml --limit vault` applies the `common`, `docker`, `tailscale`, and `compose_stack` roles. A repeat run makes no changes.

The `tailscale` role installs Tailscale from its official repository, joins the tailnet only if the host is not already connected, publishes Vaultwarden with `tailscale serve`, and opens UFW for HTTPS on `tailscale0` only. The auth key is used once; Tailscale revokes one-time keys automatically after use.

| Stack | Image | Data on the host |
|---|---|---|
| `vaultwarden` | `vaultwarden/server:1.37.5` | `/opt/stacks/vaultwarden/data` |

### Vaultwarden Settings

| Setting | Value | Reason |
|---|---|---|
| `DOMAIN` | `https://vault.<tailnet>.ts.net` | Required for correct links and attachments |
| `SIGNUPS_ALLOWED` | `false` | Enabled for one run to create the account, then disabled |
| `INVITATIONS_ALLOWED` | `false` | No one else can be invited to create an account |
| `SHOW_PASSWORD_HINT` | `false` | Hints are not shown on the login page |
| `ADMIN_TOKEN` | Not set | The admin page is disabled, so there is no admin token to protect |

`DOMAIN` and `SIGNUPS_ALLOWED` are rendered into `/opt/stacks/vaultwarden/.env` (mode `0600`) from `hosts/vault/compose/vaultwarden/.env.j2`. The tailnet name comes from the gitignored inventory, so it is not in the repository.

To create an account, the playbook is run once with `-e vaultwarden_signups_allowed=true`, then again without it.

The Vaultwarden account uses a strong master password and two-step login (TOTP). The Phase 7 backup gate passed on Nov 25, 2026, so real entries can now be stored.

## Backup

| Tier | What | Schedule |
|---|---|---|
| Tier 1 | `/opt/stacks/vaultwarden`, except `data/icon_cache`: the SQLite database, `attachments/`, `sends/`, `config.json`, `rsa_key*`, and the compose files | Daily at 02:40 |
| Tier 2 | Full VM backup | Not enabled (optional) |

Vaultwarden is stopped for a few seconds during the backup so its database is copied in a consistent state. The restic repository password must not be stored only in Vaultwarden, or Vaultwarden could not be restored. Backups are configured by the `restic_backup` role from `ansible/inventory/host_vars/vault/backup.yml`. See [ADR 0002](../decisions/0002-backup-strategy.md).

## Restore

To rebuild from scratch:

1. Clone `tmpl-debian` and configure the VM as described under [Deployment](#deployment).
2. Generate a new one-time tagged auth key and re-encrypt it into `host_vars/vault/secrets.yml`. Remove the old `vault` machine from the tailnet first, so the new one can take the same name.
3. Run `ansible-playbook playbooks/site.yml --limit vault`.
4. Stop the stack, restore `/opt/stacks/vaultwarden/data` from the latest backup, and start it again. See [Restore From Backup](../runbooks/restore-from-backup.md).
5. Sign in from a client and confirm entries are present.

**Last tested:** Nov 25, 2026. The latest snapshot was restored and a throwaway Vaultwarden started from it, with `/alive` answering and no database errors, in 1:35.

## Verification

| Check | Result |
|---|---|
| Ansible repeat run | `changed=0` |
| Listening ports on the host | 8080 on `127.0.0.1` only; 443 on the Tailscale addresses only |
| `tailscale serve status` | `https://vault.<tailnet>.ts.net` → `http://127.0.0.1:8080`, tailnet only |
| Phone on mobile data with Tailscale | Web vault loads |
| Bitwarden app (self-hosted server URL) | Logs in with TOTP |
| `nmap -Pn -p 22,80,443,8080` from a non-admin LAN device | All filtered |
| `curl http://<vault-ip>:8080` from the LAN | Times out |

## Known Issues

- None yet.
