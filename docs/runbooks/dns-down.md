# Runbook: DNS Is Down

**Applies to:** `dns` (VMID 201, AdGuard Home)
**Last tested:** Not yet tested

## When to Use

Devices on the LAN cannot open websites by name, while the same sites still load by IP address. Other symptoms:

- `nslookup example.com` times out or returns `SERVFAIL`.
- Every device is affected at the same time.
- The AdGuard Home web UI does not load.

The router hands out `dns` as the only DNS server, so when it fails, the whole LAN loses name resolution. pveLab does not depend on `dns`; it resolves through the router, so the Proxmox web UI and SSH stay reachable.

## Prerequisites

- Proxmox web UI or SSH access to pveLab (address works without DNS).
- Router admin access, in case DNS has to be moved back to the router.
- AdGuard Home credentials, stored in the password manager.

## Risks

- Changing the router's DNS bypasses ad and tracker filtering for every device until it is changed back.
- Restarting the container briefly interrupts DNS for any clients still using it.

## Procedure

Work from a device that can reach pveLab by IP address.

### 1. Restore service quickly if needed

If the outage is affecting people and the cause is not obvious within a few minutes, restore internet access first:

1. In the eero app (**Settings → Network settings → DNS**), switch DNS back to the default (your ISP's servers), or to the values saved before the switch.
2. Reconnect affected devices, or renew their DHCP leases.
3. Continue troubleshooting `dns` without time pressure.

### 2. Check the container

On pveLab:

```bash
sudo pct status 201
```

If it is stopped, start it and watch for errors:

```bash
sudo pct start 201
sudo journalctl -u pve-container@201 -n 50
```

Check resource usage in the web UI (**201 → Summary**). A full 4 GB disk usually means the query log or statistics grew too large.

### 3. Check AdGuard Home inside the container

```bash
sudo pct exec 201 -- systemctl status AdGuardHome
sudo pct exec 201 -- journalctl -u AdGuardHome -n 100
sudo pct exec 201 -- df -h /
```

Restart the service if it has stopped:

```bash
sudo pct exec 201 -- systemctl restart AdGuardHome
```

### 4. Check whether upstream DNS is the problem

If AdGuard Home is running but every query fails, it may not be reaching its encrypted upstream servers:

```bash
sudo pct exec 201 -- ping -c 3 9.9.9.9
sudo pct exec 201 -- curl -sI https://dns.quad9.net/dns-query
```

If the container has no internet access, check the gateway and the Proxmox firewall. Outbound traffic must be allowed.

### 5. Check the firewall

If AdGuard Home works from inside the container but not from the LAN, confirm the container firewall still allows DNS:

```bash
sudo cat /etc/pve/firewall/201.fw
sudo pct config 201 | grep net0     # must include firewall=1
```

The `DNS(ACCEPT)` rule must use the `lan` IP set as its source, and that IP set must cover the whole LAN.

## Verification

From any LAN device:

```bash
nslookup example.com <dns-ip>
dig @<dns-ip> doubleclick.net +short    # 0.0.0.0 means filtering works
```

The AdGuard Home **Query Log** should show new queries arriving from clients.

## Rollback

If DNS was moved back to the default in step 1, set the eero's custom DNS back to `<dns-ip>` once verification passes, and reconnect a client to confirm it is using `dns` again.
