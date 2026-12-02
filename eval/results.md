# Final results: main question set (20 covered + 4 uncovered)

Generated 2026-12-02 20:09. 20 covered + 4 uncovered questions.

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
| Retrieval hit rate, top-1 (right runbook is first) | 100% |
| Retrieval hit rate, top-3 (right runbook in results) | 100% |
| Section hit rate, top-3 (right section in results) | 100% |
| Guardrail correctly rejects uncovered questions | 75% |
| Guardrail wrongly rejects covered questions | 0% |
| Avg retrieval latency | 527 ms |
| **End-to-end:** covered questions answered | 100% |
| End-to-end: covered answered with the right runbook as source | 100% |
| End-to-end: answer text names the right runbook file | 90% |
| **End-to-end: correct "I don't know" rate (uncovered)** | 100% |
| Avg end-to-end latency | 17.5 s |
| Errors | 0 |

## Threshold analysis (best score per question)

- Lowest covered best-score: **0.657**
- Highest uncovered best-score: **0.638**
- Margin: **+0.020** (a clean cut-off exists)
- Best cut-off from these scores: **0.648** (keeps 100% of covered, rejects 100% of uncovered)

## Per question

| id | expected | top-1 result | score | src hit | sec hit | answered | correct |
|---|---|---|---|---|---|---|---|
| vpn-809 | vpn-troubleshooting.md | vpn-troubleshooting.md :: Error 809: the network connection betwee | 0.869 | yes | yes | yes | yes |
| vpn-691 | vpn-troubleshooting.md | vpn-troubleshooting.md :: Error 691: access denied because of an u | 0.829 | yes | yes | yes | yes |
| vpn-internal-sites | vpn-troubleshooting.md | vpn-troubleshooting.md :: VPN connects but internal sites do not l | 0.811 | yes | yes | yes | yes |
| pw-reset | password-reset-and-mfa.md | password-reset-and-mfa.md :: Reset a forgotten password (self-service | 0.831 | yes | yes | yes | yes |
| mfa-new-phone | password-reset-and-mfa.md | password-reset-and-mfa.md :: Set up Microsoft Authenticator on a new  | 0.809 | yes | yes | yes | yes |
| pw-locked | password-reset-and-mfa.md | password-reset-and-mfa.md :: Account locked out | 0.773 | yes | yes | yes | yes |
| outlook-password-prompt | outlook-email-issues.md | outlook-email-issues.md :: Outlook keeps asking for a password | 0.805 | yes | yes | yes | yes |
| mailbox-full | outlook-email-issues.md | outlook-email-issues.md :: Mailbox is full | 0.807 | yes | yes | yes | yes |
| out-of-office | outlook-email-issues.md | outlook-email-issues.md :: Set an out-of-office reply | 0.673 | yes | yes | yes | yes |
| email-on-laptop | intune-device-compliance.md | intune-device-compliance.md :: I cannot access email or Teams on my lap | 0.717 | yes | yes | yes | yes |
| compliance-requirements | intune-device-compliance.md | intune-device-compliance.md :: Compliance requirements | 0.770 | yes | yes | yes | yes |
| lost-laptop | intune-device-compliance.md | intune-device-compliance.md :: Lost or stolen laptop | 0.657 | yes | yes | yes | yes |
| wifi-visitor | wifi-and-network.md | wifi-and-network.md :: Connect a personal phone or visitor | 0.795 | yes | yes | yes | yes |
| dead-network-port | wifi-and-network.md | wifi-and-network.md :: Wired network ports | 0.769 | yes | yes | yes | yes |
| add-printer | printer-setup.md | printer-setup.md :: Add the follow-me printer | 0.738 | yes | yes | yes | yes |
| scan-to-email | printer-setup.md | printer-setup.md :: Scan to email | 0.827 | yes | yes | yes | yes |
| software-request | software-requests.md | software-requests.md :: Request software that is not in Company  | 0.738 | yes | yes | yes | yes |
| admin-rights | software-requests.md | software-requests.md :: Local administrator rights | 0.773 | yes | yes | yes | yes |
| new-starter-kit | new-starter-laptop.md | new-starter-laptop.md :: What a new starter receives | 0.744 | yes | yes | yes | yes |
| return-laptop | new-starter-laptop.md | new-starter-laptop.md :: Returning a laptop when leaving | 0.710 | yes | yes | yes | yes |
| unc-hotel-expenses | (not covered) | wifi-and-network.md :: Connect a personal phone or visitor | 0.587 | - | - | no | yes |
| unc-time-off | (not covered) | software-requests.md :: Request software that is not in Company  | 0.585 | - | - | no | yes |
| unc-salesforce | (not covered) | software-requests.md :: Licence for paid software | 0.638 | - | - | no | yes |
| unc-off-topic | (not covered) | wifi-and-network.md :: Connect a personal phone or visitor | 0.491 | - | - | no | yes |
