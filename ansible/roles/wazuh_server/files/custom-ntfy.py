#!/usr/bin/env python3
"""Send a Wazuh alert to ntfy.

Called by wazuh-integratord for alerts at or above the configured level:
    custom-ntfy <alert_file> <api_key> <hook_url>
The hook URL is the ntfy topic URL. Only the Python standard library is used.

Wazuh's bundled Python does not know where Debian keeps its trusted
certificate authorities, so HTTPS fails with CERTIFICATE_VERIFY_FAILED
unless we point it at the system bundle ourselves.
"""
import json
import os
import ssl
import sys
import urllib.request

SYSTEM_CA_BUNDLE = "/etc/ssl/certs/ca-certificates.crt"


def tls_context():
    # Use Debian's CA bundle; fall back to Python's defaults if it is missing
    if os.path.isfile(SYSTEM_CA_BUNDLE):
        return ssl.create_default_context(cafile=SYSTEM_CA_BUNDLE)
    return ssl.create_default_context()


def ascii_only(text):
    # HTTP headers must be plain ASCII
    return text.encode("ascii", "replace").decode("ascii")


def main():
    if len(sys.argv) < 4:
        sys.exit("usage: custom-ntfy <alert_file> <api_key> <hook_url>")

    alert_file, hook_url = sys.argv[1], sys.argv[3]
    with open(alert_file, encoding="utf-8") as handle:
        alert = json.load(handle)

    rule = alert.get("rule", {})
    agent = alert.get("agent", {}).get("name", "unknown")
    level = int(rule.get("level", 0))
    description = rule.get("description", "Wazuh alert")

    body = "{}\nAgent: {}\nRule {}, level {}".format(
        description, agent, rule.get("id", "?"), level
    )
    request = urllib.request.Request(
        hook_url,
        data=body.encode("utf-8"),
        method="POST",
        headers={
            "Title": ascii_only("Wazuh level {} on {}".format(level, agent)),
            "Priority": "urgent" if level >= 12 else "high",
            "Tags": "shield",
        },
    )
    with urllib.request.urlopen(
        request, timeout=10, context=tls_context()
    ) as response:
        if response.status >= 300:
            sys.exit("ntfy returned HTTP {}".format(response.status))


if __name__ == "__main__":
    main()
