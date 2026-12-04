# Uptime Monitoring with Uptime Kuma

**Applies to:** every host, from `mon`
**Phase:** 8, Part 1

## Goal

Know within minutes when a host or service goes down, and which one to look at first, with alerts that reach a phone even when the whole lab is down. Design decisions are in [ADR 0003](../decisions/0003-monitoring-and-alerting.md); the host is documented in [mon](../hosts/mon.md).

## Setup

- **Uptime Kuma** runs on its own unprivileged LXC, so it never fails together with what it watches.
- **Layered checks:** a ping for every host, plus a check for every service on it. The pattern of alerts shows the layer that failed:

| Alerts | Where to start |
|---|---|
| A host's ping and all its services | The guest itself |
| Services only, the host still pings | The application |
| The DNS check and every `*.lab` check | AdGuard Home |
| Everything, including `pveLab` | The Proxmox host or the network |
| healthchecks.io reports `mon` silent | `mon` itself |

- **Alerts** go to a phone through ntfy.sh, a hosted service, so they still leave the lab when it is down. healthchecks.io sends backup and heartbeat alerts to the same topic and by email.
- **Watching the watcher:** `mon` pings healthchecks.io every 5 minutes only if Kuma answers. Silence means `mon` or Kuma is down.
- **Least privilege:** each check got the narrowest network path that lets it work: one firewall rule for the Proxmox UI port (not SSH), ping rules, and a dedicated Tailscale tag allowed to reach only port 443 on servers.

## A Check That Tests Security, Not Just Uptime

The Nginx Proxy Manager admin check expects **403 Forbidden**. `mon` is not on the admin access list, so a 403 proves both that the proxy is running and that the restriction still holds. If the access list were ever removed, the check would receive 200 and alert. This was tested by temporarily adding `mon` to the access list.

## Evidence

| Test | Result |
|---|---|
| `vault` shut down | Alerts for the `vault` ping and Vaultwarden, then recovery alerts when it started |
| One container stopped on `apps` | Only that service alerted; the host ping stayed green |
| `mon` added to the admin access list | The 403 check failed as designed |
| Kuma stopped | healthchecks.io alerted through ntfy |

## What I Learned

- **Monitoring needs its own failure plan.** The first design had nothing watching Kuma. The heartbeat closes that gap, and it has to know about planned downtime (the nightly backup) or it would page every night.
- **Hardening affects monitoring.** The Proxmox UI and Vaultwarden were deliberately unreachable from the new host. Each needed an explicit, narrow exception, which is better documented than a broad "allow the monitor everything" rule.
- **Maintenance windows should cover only planned downtime.** Each host whose backup stops a service has its own 15-minute window that pauses only that host's service checks, because every paused minute is time when a real outage would go unreported. The first window also failed silently: Kuma had filled in a one-day effective date range, so the recurring window expired after creation. A window that never opens looks exactly like one that works until a night of alerts proves otherwise.
- **Most failures were typos.** A wrong container ID and a mistyped tailnet name caused the two problems during setup; `curl -sS` (show errors) found the second one quickly where `curl -s` hid it.
