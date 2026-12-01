# Security

## Report a problem

Use GitHub's private report: **Security → Report a vulnerability** on this repository. Do not open a public issue for a flaw that could let someone move the machine, switch the lamp or read another person's data. Response time: [TBD].

## What is protected, and how

| Risk | Protection | Checked by |
|---|---|---|
| A web page on another site drives the machine | The app listens on `127.0.0.1` only; requests with another `Origin` are refused | `test_cross_origin_post_refused_and_ui_served` |
| DNS rebinding (a hostile page reaching the app under its own name) | Requests whose `Host` is not this computer are refused | `test_dns_rebinding_host_refused` |
| A stranger on the Wi-Fi (phone mode, `--lan`) | Off by default; devices must scan a pairing code; cookie is `HttpOnly`, `SameSite=Strict`; codes compared in constant time; the code is taken out of the address bar once the device is paired | `test_lan_needs_pairing_and_refuses_other_hosts`, `test_the_pairing_code_leaves_the_address_bar` |
| Injected script, clickjacking | Content Security Policy (CSP): scripts from the app only, no inline script, no `eval`, page cannot be framed; `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy` | `test_security_headers_and_body_limit` |
| Oversized or malformed requests | Body limit 1 MiB; inputs validated; errors never include a stack trace | `test_inputs_validated` |
| Unsafe motion | Soft limits, homing required, e-stop cuts motor power in hardware; software cannot override it | `test_home_must_be_range_end`, `test_no_slip_no_drift_and_soft_limits_always_restored`, stage 01 |
| Supply chain | Parts lists from three named stores; Python dependencies are few and named in `pyproject.toml`; workflows use least-privilege `permissions` | `make check` |

## Limits

- Phone mode uses plain HTTP on the local network: anyone who can capture that network's traffic can read the pairing cookie. Use it on a network you trust.
- The website is static (GitHub Pages) and sets no response headers; it collects nothing and has no login.
- The website keeps a copy of the pages you opened, on your device, for use without a network (`docs/sw.js`: this site's own files only, plain downloads only, network first). Nothing is sent anywhere. Clear it in the browser's site-data settings (`test_offline.py`).
- The pairing code is still part of the QR code and of the installed phone app's start address: treat a photo of the QR code like a key.
- No external security review has been done.
