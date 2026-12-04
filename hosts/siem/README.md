# siem

Wazuh's local rules, copied to `/var/ossec/etc/rules/` by Wazuh's manager role (`wazuh_manager_config.ruleset.rules_path`).

| File | Purpose |
|---|---|
| `wazuh/rules/homelab_rules.xml` | Rule 100100: drops rootcheck alerts for LXC's own files in `/dev` |

Documentation: [docs/hosts/siem.md](../../docs/hosts/siem.md)
