# Final results: hard hold-out set (10 covered + 8 uncovered)

Generated 2026-12-02 20:14. 10 covered + 8 uncovered questions.

## Configuration

| Setting | Value |
|---|---|
| Chunk max chars / overlap | 1200 / 200 |
| Top-k | 3 |
| Similarity threshold | 0.6 |
| Embedding model | nomic-embed-text |
| Chat model | llama3.2 (ollama) |

## Results

| Metric | Value |
|---|---|
| Retrieval hit rate, top-1 (right runbook is first) | 90% |
| Retrieval hit rate, top-3 (right runbook in results) | 100% |
| Section hit rate, top-3 (right section in results) | 100% |
| Guardrail correctly rejects uncovered questions | 0% |
| Guardrail wrongly rejects covered questions | 0% |
| Avg retrieval latency | 747 ms |
| **End-to-end:** covered questions answered | 100% |
| End-to-end: covered answered with the right runbook as source | 100% |
| End-to-end: answer text names the right runbook file | 80% |
| **End-to-end: correct "I don't know" rate (uncovered)** | 100% |
| Avg end-to-end latency | 14.8 s |
| Errors | 0 |

## Threshold analysis (best score per question)

- Lowest covered best-score: **0.645**
- Highest uncovered best-score: **0.755**
- Margin: **-0.110** (groups overlap: no perfect cut-off)
- Best cut-off from these scores: **0.678** (keeps 80% of covered, rejects 88% of uncovered)

## Per question

| id | expected | top-1 result | score | src hit | sec hit | answered | correct |
|---|---|---|---|---|---|---|---|
| h-vpn-short | vpn-troubleshooting.md | vpn-troubleshooting.md :: Error 809: the network connection betwee | 0.837 | yes | yes | yes | yes |
| h-pw-expired | password-reset-and-mfa.md | vpn-troubleshooting.md :: Error 691: access denied because of an u | 0.736 | yes | yes | yes | yes |
| h-2fa-phone | password-reset-and-mfa.md | password-reset-and-mfa.md :: Lost or replaced phone and cannot approv | 0.656 | yes | yes | yes | yes |
| h-phishing | outlook-email-issues.md | outlook-email-issues.md :: Outlook keeps asking for a password | 0.682 | yes | yes | yes | yes |
| h-offline | outlook-email-issues.md | outlook-email-issues.md :: Cannot send or receive mail | 0.879 | yes | yes | yes | yes |
| h-bitlocker | intune-device-compliance.md | intune-device-compliance.md :: I cannot access email or Teams on my lap | 0.682 | yes | yes | yes | yes |
| h-teams-blocked | intune-device-compliance.md | intune-device-compliance.md :: I cannot access email or Teams on my lap | 0.754 | yes | yes | yes | yes |
| h-printer-offline | printer-setup.md | printer-setup.md :: Printer shows offline | 0.766 | yes | yes | yes | yes |
| h-badge | printer-setup.md | printer-setup.md :: Badge not recognised | 0.800 | yes | yes | yes | yes |
| h-install-app | software-requests.md | software-requests.md :: Install approved software | 0.645 | yes | yes | yes | yes |
| h-unc-mac | (not covered) | password-reset-and-mfa.md :: Reset a forgotten password (self-service | 0.755 | - | - | no | yes |
| h-unc-zoom | (not covered) | wifi-and-network.md :: Connect a personal phone or visitor | 0.611 | - | - | no | yes |
| h-unc-mobile | (not covered) | printer-setup.md :: Add the follow-me printer | 0.674 | - | - | no | yes |
| h-unc-room | (not covered) | wifi-and-network.md :: Connect a personal phone or visitor | 0.674 | - | - | no | yes |
| h-unc-travel | (not covered) | new-starter-laptop.md :: Missing access to a system | 0.618 | - | - | no | yes |
| h-unc-holidays | (not covered) | wifi-and-network.md :: Connect a personal phone or visitor | 0.617 | - | - | no | yes |
| h-unc-linux | (not covered) | new-starter-laptop.md :: First sign-in on day one | 0.640 | - | - | no | yes |
| h-unc-ceo | (not covered) | wifi-and-network.md :: Overview | 0.629 | - | - | no | yes |
