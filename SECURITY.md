# Security

EvalGate is an early-stage evaluation harness, not a security sandbox or a guarantee of agent safety. Use trusted configurations and adapters. Python and command adapters execute code with the privileges of the evaluation process. Run untrusted agents or inputs only in an appropriately isolated, least-privilege environment. Never put production credentials or real customer data into example cases, reports or public issues.

## Report a vulnerability

Use GitHub's [private vulnerability reporting](https://github.com/Arcan17/evalgate/security/advisories/new) if enabled. If private reporting is unavailable, use the contact method on the maintainer's [GitHub profile](https://github.com/Arcan17) to request a private reporting channel without including exploit details in the initial message.

Include the affected version or commit, observed impact, environment, and a minimal redacted reproduction. Please do not disclose reproducible exploit details in public issues. Do not test systems without authorization.

## Scope and limits

The current project has a [v0.1.0 tag](https://github.com/Arcan17/evalgate/tree/v0.1.0). There is no promised security response SLA or long-term support schedule. Review the [known limits](README.md#known-limits-honest-list), including regex safety and adapter timeouts. A subprocess timeout does not provide a sandbox or guarantee termination of every descendant process.
