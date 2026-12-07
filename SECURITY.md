# Security reporting

Please report security issues via a
[GitHub Issue](https://github.com/GrumpyKitten81/NewsCrawlerHermes/issues/new).
GitHub Issues are public after the repository is published.

Describe the affected version, the impact and steps to reproduce
with synthetic data. Do not attach API keys, passwords, personal profiles,
databases or uncleaned logs. For sensitive details, initially publish only a
cleaned summary and wait for discussion in the issue.
There is currently no guaranteed response time or fixed support period.

## Secure operation

- Use credentials exclusively via explicitly configured secret sources.
- Do not include local profiles, data, backups and configurations in Git.
- Activate SMTP only deliberately; clarify unclear mail acceptance before a retry.
- Keep the local Strata model separately up to date; there is no cloud fallback.
- Pay attention to updates and security warnings for Python dependencies.
