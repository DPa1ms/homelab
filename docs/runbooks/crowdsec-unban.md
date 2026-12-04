# Runbook: Unblock a Banned Address

**Applies to:** `apps` (CrowdSec)
**Last tested:** Dec 4, 2026, during Phase 8 setup

## When to Use

- A device on the LAN suddenly cannot reach any `*.lab` site, or SSH to `apps` times out, while other devices work.
- An ntfy alert reports a CrowdSec ban for an address you recognise.
- A test or exercise has finished and the attacking device should be unblocked.

## Prerequisites

- SSH access to `apps` from the admin workstation. The admin workstation is whitelisted, so it cannot be banned.

## Risks

- Removing a ban for a device that really is compromised lets it straight back in. Check the alert first.
- A device that keeps triggering the same scenario will be banned again within minutes.

## Procedure

1. See why the address was banned:

    ```bash
    sudo cscli decisions list
    sudo cscli alerts list --ip <address>
    sudo cscli alerts inspect <alert-id> -d     # the log lines that triggered it
    ```

2. Decide whether the ban was correct. A real attack goes to [Security Incident Response](README.md#9-security-incident-response) instead.

3. Remove the ban:

    ```bash
    sudo cscli decisions delete --ip <address>
    ```

4. If the device is trusted and keeps being banned (a new monitoring tool, for example), add it to the whitelist in the inventory rather than unbanning it repeatedly: extend `crowdsec_whitelist_cidrs` in `ansible/inventory/host_vars/apps/crowdsec.yml`, then run `ansible-playbook playbooks/site.yml --limit apps`.

## Verification

- `sudo cscli decisions list` no longer shows the address.
- The device can load `https://budget.lab.<domain>` again.

## Rollback

To ban an address by hand: `sudo cscli decisions add --ip <address> --duration 4h --reason "manual ban"`.
