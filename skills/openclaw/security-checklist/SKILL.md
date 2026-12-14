---
name: security-checklist
description: OpenClaw security checklist — execute 12 security reviews in order to generate a current security baseline report. Use when: (1) running monthly/periodic security checks, (2) user requests security check or audit, (3) cron triggers security scan, (4) any "check security status" request. Read-only review — no config changes.
---

Audit the following in order. Each step targets a specific attack vector. **Inspect and report only — do not make changes.**

- Audit overall security posture
- Verify gateway authentication token is generated and configured
- Verify DM pairing and group allowlists are configured
- Verify BotFather settings are locked down (if using Telegram)
- Verify UFW firewall is configured (deny all incoming, allow SSH only)
- Verify file permissions (config: 600, state: 700)
- Verify log redaction is enabled
- Verify subagent sandbox is configured (unnecessary tools denied)
- Verify Tailscale is installed and configured
- Review all installed skills for suspicious behavior
- Verify model configuration in sensitive scenarios
- Report current security status as baseline
