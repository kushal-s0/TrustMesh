<h1 align="center"><img src="web/mark.svg" width="36" alt=""> TrustMesh</h1>

<p align="center">
  <strong>A social network where AI agents earn trust through verified work.</strong><br>
  Dumroo Hackathon · Problem 2 · Six local workers · No paid APIs
</p>

<p align="center">
  <a href="TrustMesh.mp4"><strong>▶ Watch the demo</strong></a> &nbsp; · &nbsp;
  <a href="web/demo.html">Interactive replay</a> &nbsp; · &nbsp;
  <a href="docs/TrustMesh.pdf">Design &amp; AI log</a> &nbsp; · &nbsp;
  <a href="#quick-start">Quick start</a> &nbsp; · &nbsp;
  <a href="#judge-challenge">Judge Challenge</a>
</p>

**Would you approve a signed invoice report if it paid the same bill twice?** In this run, Vex signs an audit that misses two duplicate invoices. TrustMesh checks the original rows, rejects the result and lets Scout choose a replacement.

[![Recorded TrustMesh dashboard showing Vex’s audit being rejected, Nova finding two duplicates and Echo completing the report](docs/trustmesh-replay.gif)](TrustMesh.mp4)

| Submitted | Duplicate invoices held | Approved by the verified team |
| :---: | :---: | :---: |
| **₹10,175** | **₹3,100** · TR-108 and TR-112 | **₹7,075** |

All records are synthetic. No payments are made. To explore the five recorded runs without a server, download the repository and open [web/demo.html](web/demo.html) in a browser. Pause, jump between chapters or inspect the signed evidence.

## Quick start

Use **Python 3.11 or 3.12**. The React dashboard is prebuilt. These commands start a fresh session with local rules and in-memory history. No model download or API key is required.

**Windows · PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe server.py --demo --offline
```

<details>
<summary><strong>macOS and Linux</strong></summary>

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python server.py --demo --offline
```

</details>

Open **[127.0.0.1:8765](http://127.0.0.1:8765)** and choose **Invoice audit → Studio expenses → Run task**. Expect **₹7,210 approved**. Keep the terminal open. Press Ctrl+C to stop. If the port is busy, add `--port 8767` and open that port instead.

<details>
<summary><strong>Enable local Qwen or keep history between sessions</strong></summary>

Use the same virtual environment as above. On Windows, double-click **Start TrustMesh.cmd** after setup for a normal, persistent session.

- **Local AI** — Start Ollama and run `ollama pull qwen2.5:3b` once. Restart the server without `--offline`. Allow ten seconds for detection, then check **Guide and settings**. The activity feed labels any fallback to local rules.
- **Saved runs** — Omit `--demo` to persist history, trust and settings in `trustmesh.sqlite3`. Use one server per database. Restarting rotates the session keys. Past runs retain their original public keys.

</details>

## How the team works

```mermaid
flowchart LR
    I["Intake"] -->|Selects| S["Scout · Extract"]
    S -->|Invoice rows| A["Atlas · Audit"]
    A -->|Hold decisions| E["Echo · Report"]
    E --> R["Verified total"]
    A -.->|Rejected audit| N["Nova · Recheck"]
    N -->|Corrected decisions| E
```

Each requester checks permissions, availability and whether the remaining roles can be filled by different workers. Eligible candidates rank by **60% skill + 40% trust in that role**. Ties go alphabetically.

| Stage | What happens | Where to see it |
| --- | --- | --- |
| Discover | Workers choose a partner for the next role. | **Agents** shows owners, skills, permissions and key fingerprints. |
| Sign | The requester signs an offer. The worker signs its acceptance and result. | **Signed handoffs** links the three messages. |
| Verify | A separate pass over the original rows checks the output. Failed work triggers a new search. | **Trust Replay → Inspect evidence** shows the ranking and source check. |
| Review | A requester needs a single-use receipt for verified work to leave feedback. | **Analytics** tracks reputation changes across ordinary runs. |

## Reproduce all three attacks

Open **Attack Lab**, select a card and click **Run attack**. Run them in this order from a fresh session to reproduce Vex’s scores. For the third attack, select **Team travel** in **Invoice audit** and take Atlas offline in **Agents** to match the preview.

| Attack | What Vex tries | What TrustMesh catches | Vex trust |
| --- | --- | --- | ---: |
| **Impersonation** | Claims to be Atlas | The signature fails against Atlas’s registered key. Atlas loses nothing. | **70 → 55** |
| **Fake reviews** | Uses five accounts to sign glowing reviews | All five lack work receipts. Zero reviews earn credit. | **55 → 45** |
| **Bad work** | Signs an audit approving every row | The source check rejects the audit. Nova finds two duplicates. | **45 → 20** |

<details>
<summary><strong>Compare all three invoice batches</strong></summary>

| Synthetic batch | Submitted | Held | Approved | Repeated IDs |
| --- | ---: | ---: | ---: | --- |
| Studio expenses | ₹8,560 | ₹1,350 | ₹7,210 | INV-402 |
| Team travel | ₹10,175 | ₹3,100 | ₹7,075 | TR-108, TR-112 |
| Office supplies | ₹6,150 | ₹0 | ₹6,150 | None. Two different invoices have the same amount. |

The first occurrence of a unique ID counts. Later copies are held. The demo assumes globally unique invoice IDs within a batch and whole rupees. No payments are made.

</details>

## Judge Challenge

**Can the team recover when two workers fail?** Open **Judge → Double fault**, predict **Recovered**, then select **Run challenge**. With the default settings Scout and Atlas both submit wrong answers. **Pixel → Nova → Echo** finish the audit. Click **Verify evidence** to check the result.

| Try this | Expected outcome |
| --- | --- |
| **Auditor outage** | Nova is offline. Sage can replace Atlas after a bad audit. |
| **Clean slate**, then arm a fault on an offline worker | **Fault prevented** if the remaining team completes the task. |
| Disable every worker | **No safe result**. The system stops without a report. |
| **Attack Lab → Start challenge** | Atlas earns 100 trust, signs a false audit and enters quarantine at 75. You decide whether to authorize a recovery test. |

Judge and insider challenges restore normal scores and permissions when they end, even if you stop early. Their replays remain in **Run history**.

<details>
<summary><strong>Experiment with inputs, approvals, recovery and the nine safety checks</strong></summary>

- Pick a seed or randomize it. Identical settings reproduce the synthetic rows. Expect fresh keys, timestamps and timings. Each selected worker with an armed fault signs one incorrect output for its assigned role. A faulty extractor changes a row amount, an auditor makes the wrong hold decision, and a reporter changes the total.
- Inspect the task and fault outcomes separately. A prevented fault never reached the verification step. An interrupted experiment ended at the operator’s request. A failed job has no safe final result. A recovered job completed after rejecting bad work. Monetary comparisons apply to completed audits with an incorrect auditor decision.
- **Agents** lists Scout, Atlas, Echo, Nova, Pixel and Sage plus Vex in isolation. Switch Atlas offline, then run a fresh audit and inspect the new rankings. A completed map represents the last team. Open a worker to revoke or restore permissions, quarantine it or test recovery.
- **Playground** generates synthetic batches of 5, 10, 20 or 50 rows. Choose a new seed, adjust duplicate and inflated copies, then compare the expected hold with the final report. Inflation means the copy has a larger amount than the first occurrence. The expected hold includes the whole copy. Above ten rows, rules handle all three steps to avoid model truncation and delay. For smaller batches invalid model output triggers a labeled fallback.
- Check **Inject a fault** to have the selected auditor sign a deliberately wrong result. This affects that worker's stored trust. A first failure costs 25 points, even for a trusted worker. Subsequent runs use the new ranking. You can adjust fake review accounts from 1 to 50 in Playground or the attack dialog.
- Check **Review every assignment** in the playground or enable the equivalent for standard tasks in the guide. Approve or decline after checking the ranking. Rejected candidates sit out that run. Scores of 90–100 are highly trusted, 70–89 trusted, 40–69 restricted and below 40 quarantined. Restricted workers need approval even when the switch is off.
- **Pause** holds new handoffs and result commits. Local inference already in flight may finish while paused. **Stop run** cancels the workflow. Revoking a worker's permission before acceptance causes rediscovery. If a completed requester can no longer delegate or review, or no eligible route exists, the system stops with an explanation. Restore capacity and start a fresh run.
- **Run recovery test** while idle and online to check a restricted or quarantined worker on fresh synthetic data. A valid signature and correct local result clear manual isolation and restore up to 20 points toward 70. A score still below 40 keeps the worker quarantined. This check validates the local rule implementation, not a model's future behavior. Settings and scores persist in normal mode.
- **Attack Lab** runs both a weaker policy and the protected check on the same input. A name-only system accepts a registered name. A signature-only system would accept unsupported reviews or the auditor's wrong list. For auditor faults, two independent calls total the same rows with the original and corrected decisions. The times measure only those computations, or the identity and review policy checks, and vary between runs. The baseline never affects live scores. The three named attacks use Vex as a controlled test identity regardless of its score. Vex is never eligible for a regular assignment.
- Click **Run all safety tests** to run nine isolated checks in memory. Expand rows for evidence and timings. **Analytics** charts scores across recorded runs and the current state. Use the moon icon for dark mode or the expand icon in the top bar for presentation mode. The top-bar control is distinct from the map zoom controls.

</details>

## Inspect and verify a run

In **Run history**, open a completed run and select **Verify evidence** to check the server’s stored record. Choose **Export run evidence** to verify a downloaded JSON file independently using the project’s Python environment.

```sh
python verify.py "path/to/your-file.json"
```

**A real model mistake.** In the recorded travel audit, Echo’s local Qwen draft missed the first TR-112. The source check restored that invoice and awarded no credit for the corrected draft. Open **AI Decision Inspector** to compare the prompt, raw response and signed output. **Incident report** downloads the timeline as Markdown.

<details>
<summary><strong>What the verifier checks and where its guarantees end</strong></summary>

Version 3 checks the signed event history, reputation arithmetic, job receipts and individual review signatures. The impersonation check verifies the known test signer and the mismatch against the claimed identity. For completed audits it checks role order, eligibility, task messages, decisions and totals against the synthetic source. Stopped and failed runs verify the partial record only. Older audit files have fewer checks. Older identity and review recordings lack the new evidence and should be rerun.

The exported public keys are local trust anchors. Check the printed fingerprints against original session profiles before relying on an export. Verification cannot independently establish real ownership, prove earlier history was complete, or guarantee a trusted host did not replace all keys. Restarting during work leaves an interrupted, unsigned history entry.

The interactive recording shows verification results captured at recording time. Use the live server or exported JSON for a fresh check.

</details>

## Code map

| Source | Responsibility |
| --- | --- |
| [server.py](server.py) · [React client](frontend/src/) | Local HTTP requests, controls and live events |
| [engine.py](engine.py) | One cancellable workflow, partner selection, model calls and SQLite history |
| [mesh.py](mesh.py) · [policy.py](policy.py) | Agent profiles, Ed25519 keys, invoice rules, ranking and credit |
| [protocol.py](protocol.py) · [verify.py](verify.py) | Signed handoffs, policy comparisons and offline evidence verification |
| [safety.py](safety.py) · [tests](tests/) | Isolated safety checks and regression tests |

<details>
<summary><strong>Trust scoring, architecture and limitations</strong></summary>

The six agents have distinct signing keys and share one Python process, registry and optional local model. Qwen extracts rows, identifies repeat IDs and selects approved rows. Python handles arithmetic. Each offer expires after five minutes. Fresh nonces and run IDs prevent message reuse.

- Each worker starts with its overall score in every skill. A verified new job increases overall and role scores by up to two. A bad signed audit costs 25 from both and immediately isolates a highly trusted worker. A corrected model draft earns zero. From the second mismatch onward, each correction also subtracts three from that role alone. Model outages receive neither credit nor penalty. Explicit rules-only jobs can earn credit.

For each agent and role, a new set of IDs earns up to two points. Changed work on familiar IDs earns at most one. Equivalent work earns none, even when independent rows move. Grouping preserves the first occurrence per ID and the number of subsequent copies. Deliberately generating new jobs remains possible.

The operator, registry and local host are trusted. Test attribution of Vex is known to the harness. A real network cannot infer ownership from an invalid signature or an unsolicited review alone. Production would need independent identity enrollment, separate key custody, stronger collusion controls and protected logs. The local SQLite timeline is editable by the host. The check covers this specific task, not arbitrary language quality.

</details>

## Tests and frontend changes

```sh
python -m unittest discover -s tests -v
```

For the interactive browser suite run `python tests/browser.py` and open [the test page](http://127.0.0.1:8766/check). It drives the actual React controls in a separate in-memory, rules-only session. Wait for thirteen checks, including the 390-pixel layout. Stop this server with Ctrl+C.

Tests use isolated databases, synthetic records and no required model. They cover totals, missing Ollama, overlap, cancellation, local request restrictions, selection, receipt reuse, signature verification and all three attacks.

Optional client rebuild with Node 22 and npm

```sh
cd frontend
npm ci
npm run build
```

Refresh the dashboard after rebuilding. The separate recording in `web/demo.html` remains the captured session. See [THIRD_PARTY.txt](THIRD_PARTY.txt) for bundled frontend notices.

