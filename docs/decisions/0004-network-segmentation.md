# ADR 0004: Network Segmentation and Address Plan

**Date:** 11/25/26
**Status:** Accepted
**Decision:** No VLANs for now; a reserved address plan identifies traffic sources, and host firewalls remain the security boundary

## Context

The roadmap included VLAN segmentation (management, servers, clients, IoT) as a Phase 8 project. VLANs need a router and switch that support VLAN tagging, and the current network hardware does not.

The purple-team exercise also needs an attacker device whose traffic can be told apart from normal traffic in logs.

## Decision 1: Skip VLAN Segmentation

VLANs are not implemented. The project is revisited if VLAN-capable hardware is added.

### Consequences

- Every device, including household devices and guests, is on the same network segment.
- Lab services are protected by the Proxmox firewall, UFW on the VMs, Nginx Proxy Manager access lists, and Tailscale, not by network separation.

## Decision 2: Reserved Address Ranges

Addresses are assigned in three groups:

| Group | Assignment |
|---|---|
| Lab infrastructure | Static addresses in a reserved range that automatic DHCP never hands out |
| Ordinary devices | Automatic DHCP pool |
| Attacker device | A reservation outside both the lab range and the DHCP pool |

The actual ranges are kept in the private record and not published.

### Reasons

- An address in a log shows at a glance whether traffic came from the lab, an ordinary device, or the attacker.
- Wazuh, CrowdSec, and firewall logs become easier to read during the purple-team exercise.

### Limits

This is **identification, not isolation**. Any device can still send traffic to any address on the network, and an attacker can change its own address. Firewall rules that trust an address range trust anything that takes an address in it. The purple-team exercise tests whether the real controls hold.

## Decision 3: Existing Kali Laptop as the Attacker

The purple-team exercise uses an existing Kali Linux laptop on the LAN, not a Kali VM on `pveLab`.

### Reasons

- It acts like a compromised household device, which is a realistic threat for this network.
- It is a non-admin device, so it tests the firewall rules and access lists built in earlier phases.
- It uses no lab resources.

### Conditions

- Written rules of engagement before the exercise: scope (`dns`, `apps`, `vault`, `mon`, `siem`, and `pveLab`'s web UI and SSH), out-of-scope systems (the router, other household devices, Tailscale's infrastructure, anything on the internet), time window, and stop conditions.
- The laptop's clock is synchronized and its sessions are recorded with timestamps, so attacks can be matched against detections.
- The laptop stores no lab secrets and is not added to the `management` IP set.
