# Docker and the Firewall

**Applies to:** `apps` (and `vault` from Phase 6)
**Phase:** 5 — Applications infrastructure

Docker publishes container ports through its own firewall rules, which take effect before UFW. A port that UFW denies can still be reachable if a container publishes it. This homelab handles that by publishing almost nothing and filtering outside the VM, rather than relying on UFW.

## The Problem

When a container publishes a port (for example `ports: ["8080:80"]`), Docker adds NAT and forwarding rules to iptables. Incoming traffic to that port is redirected to the container before it reaches UFW's input rules, because it is forwarded traffic rather than traffic addressed to the host itself.

The result:

| Firewall says | Container publishes | Actual result |
|---|---|---|
| UFW: deny all incoming | `8080:80` | Port 8080 is reachable from the network |

This surprises many administrators, because `ufw status` shows the port as blocked.

## Controls

The homelab uses three layers so that no single setting protects a service on its own.

### 1. Publish as Little as Possible

| Container | Published ports | How it is reached |
|---|---|---|
| Nginx Proxy Manager | 80, 443 on all interfaces; 81 on `127.0.0.1` only | Directly by LAN clients |
| Actual Budget | None | Through Nginx Proxy Manager on the shared `proxy` network |

Application containers join a shared Docker network instead of publishing ports. Nginx Proxy Manager reaches them by container name (`actual:5006`). A port that is never published cannot be exposed, whatever the firewall does.

Binding a port to `127.0.0.1` keeps it on the host. The Nginx Proxy Manager admin UI uses this, and is reached either through an SSH tunnel or through an HTTPS proxy host with an access list.

### 2. Filter Outside the VM

The Proxmox firewall filters traffic at the bridge, before it enters the VM. Docker's rules inside the VM cannot change it.

| Direction | Port | Source |
|---|---|---|
| IN | 443, 80 | LAN |
| IN | 22 | Admin workstation |
| IN | Ping | LAN |
| Everything else | — | Dropped (input policy `DROP`) |

If a container were accidentally published on a new port, this layer would still block it.

The firewall only applies when the **Firewall** option is enabled on the VM's network device (`firewall=1`). This was set before the VM's first boot, after discovering the same requirement on `dns` in Phase 4.

### 3. Restrict the Admin Interface by Source

The Nginx Proxy Manager admin UI is served at `https://npm.lab.<domain>` behind an access list that allows only the admin workstation. Other LAN devices receive `403 Forbidden` before reaching the login page, and the login itself travels over HTTPS.

## Verification

On the host:

```bash
sudo ss -tlnp | grep -E ':(80|81|443|5006)\b'
docker ps --format '{{.Names}}\t{{.Ports}}'
```

Expected: 80 and 443 on all interfaces, 81 on `127.0.0.1` only, and nothing for Actual Budget. A port appears in `docker ps` with `->` only when it is published; Actual Budget shows `5006/tcp` without an arrow, meaning the port is declared by the image but not published.

From a non-admin LAN device:

```bash
nmap -Pn -p 22,80,81,443,5006 <apps-ip>
```

Expected: 80 and 443 open; 22, 81, and 5006 filtered.

## Alternatives Considered

| Option | Why it was not used |
|---|---|
| Rely on UFW alone | Docker bypasses it for published ports |
| Add rules to Docker's `DOCKER-USER` chain | Works, but adds hand-written iptables rules inside each VM; the Proxmox firewall achieves the same result in one place |
| Disable Docker's iptables management (`"iptables": false`) | Breaks container networking and requires manual NAT rules |
| Publish the admin UI on port 81 to the admin workstation | The login would travel over plain HTTP, and the Proxmox firewall would be the only restriction |
