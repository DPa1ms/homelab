# Runbook: Certificate Renewal

**Applies to:** `apps` (Nginx Proxy Manager, `*.lab.<domain>` wildcard certificate)
**Last tested:** Not yet tested

## When to Use

- A browser shows a certificate warning for any `*.lab` site.
- The certificate in Nginx Proxy Manager expires in less than 14 days.
- The Cloudflare API token has been rotated, revoked, or may have leaked.

Nginx Proxy Manager renews Let's Encrypt certificates automatically before they expire. Let's Encrypt certificates are valid for 90 days, so a certificate close to expiry usually means automatic renewal has been failing.

## Prerequisites

- Access to `https://npm.lab.<domain>` from the admin workstation, or an SSH tunnel: `ssh -L 8181:127.0.0.1:81 apps`, then `http://localhost:8181`.
- SSH access to `apps`.
- Cloudflare dashboard access, if the token needs replacing.

## Risks

- Let's Encrypt limits how many certificates can be issued for the same domain in a week. Repeated failed attempts can trigger a temporary block, so fix the cause before retrying.
- The Cloudflare token is stored on `apps` in plain text inside Nginx Proxy Manager's data. Never copy it into documentation, chat, or version control.

## Procedure

### 1. Check the current certificate

From the admin workstation:

```bash
echo | openssl s_client -connect budget.lab.<domain>:443 -servername budget.lab.<domain> 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates
```

In Nginx Proxy Manager, **Certificates** shows the expiry date of each certificate.

### 2. Try a manual renewal

In Nginx Proxy Manager, open the certificate's menu and choose **Renew Now**. If it succeeds, go to [Verification](#verification).

### 3. Read the error

```bash
ssh apps 'docker logs npm --since 1h 2>&1 | grep -iE "certbot|letsencrypt|cloudflare|error"'
```

| Error mentions | Likely cause | Fix |
|---|---|---|
| Authentication, `403`, or invalid token | Token revoked, expired, or missing permission | Step 4 |
| Timeout waiting for DNS propagation | The TXT record was not visible in time | Increase propagation seconds to 120 and retry once |
| Rate limit | Too many recent attempts | Wait until the time in the error, then retry once |

### 4. Replace the Cloudflare API token

1. In the Cloudflare dashboard, go to **My Profile → API Tokens** and create a token from the **Edit zone DNS** template, limited to the one zone.
2. Save it in the password manager.
3. On `apps`, find the credentials file used by the certificate:

    ```bash
    ssh apps 'sudo ls /opt/stacks/npm/letsencrypt/credentials/'
    ```

4. Replace the token in that file without displaying it:

    ```bash
    ssh apps 'sudoedit /opt/stacks/npm/letsencrypt/credentials/<credentials-file>'
    ```

    The file contains one line: `dns_cloudflare_api_token=<token>`.

5. Repeat step 2.
6. Revoke the old token in the Cloudflare dashboard.

## Verification

- The `openssl` check in step 1 shows a new `notAfter` date about 90 days away.
- `https://budget.lab.<domain>` loads without a certificate warning.

## Rollback

Renewal does not remove the existing certificate. If a renewal attempt fails, the current certificate keeps working until its expiry date.
