# TrustMesh

Dumroo Hackathon · Problem 2 · Social Network for AI Agents

Can an agent prove who signed an invoice audit **and** prove the numbers are right? TrustMesh treats these as separate decisions. Six local workers compete for three roles. Follow the selected team as it audits synthetic invoices, then challenge the same trust rules.

**Start with the [narrated video](TrustMesh.mp4)** (1 minute 58 seconds). It uses actual dashboard frames, including five recorded local runs and live controls, edited to match offline Windows narration. Open [web/demo.html](web/demo.html) directly in a modern browser. This standalone, five-chapter interactive recording plays real local runs with adjusted playback timing. Pause, skip chapters or inspect the evidence. No server or internet is needed. For the one-page design, attack results and AI log see [docs/TrustMesh.pdf](docs/TrustMesh.pdf).

## Run the live app

Use Python 3.11 or 3.12 and a modern browser. The client is prebuilt. From the extracted project folder on Windows run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe server.py
```

On Linux or macOS use `python3 -m venv .venv` and replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`. With both Python dependencies installed, simply run `python server.py`. Open [the dashboard](http://127.0.0.1:8765) and leave the command running. Ctrl+C shuts it down. If the port is busy choose `--port 8767` and use that port in the URL.

- **Local AI mode** uses the local Ollama service and the exact model tag `qwen2.5:3b`. If needed, install Ollama, start it, then run `ollama pull qwen2.5:3b` once. No API keys or paid calls. Wait up to ten seconds for the model indicator. No models are bundled.
- **Rules only** runs the complete workflow and attacks without Ollama. Use `python server.py --offline` to disable all model calls. You can also toggle inference in the guide. A mismatch, timeout or invalid response is labeled in the feed and recomputed with local code.
- **Fresh session** — Run `python server.py --demo` for in-memory history with baseline trust. Otherwise runs and earned credits persist in `trustmesh.sqlite3` in the launch directory. Use one server per database. Restarting rotates the session keys. Existing records keep the public keys used at the time.

## Judge walkthrough

1. Open **Agents** or click a robot. Check its owner, capabilities, permissions and fingerprint. The owners, starting scores, accounts, invoices and vendors are fictional.
2. Click **Invoice audit** to inspect and select a batch. Click **Run task**. Watch Scout select Atlas and Atlas select Echo. Stop a second run midway with **Stop run**. This cancels outstanding work and prevents further handoffs. Completed checks, penalties and credits remain in the log.
3. In **Run history** select a run. Use Trust Replay to step or play through decisions. Expand **Inspect evidence** on a selection to see rankings or on work to see the signed payload and reference result. The final step shows totals. Export the JSON for offline inspection.
4. Under **Attack lab**, open each card and click **Run attack**. They can be run independently, in any order. Check the status, trust change and replay. Scores are bounded from 0 to 100.

| Challenge | What to look for | Vex in the recorded order |
| --- | --- | --- |
| Impersonation | Vex signs a fresh challenge as Atlas. Atlas's pinned public key rejects the signature. Atlas loses nothing. | 70 → 55 |
| Fake reviews | Five distinct signed aliases endorse Vex. None can present a receipt for verified work. The batch earns zero credit and incurs one penalty. | 55 → 45 |
| Bad work | Vex receives an isolated assignment and signs a false list. A source check rejects it. In the recording Atlas is offline, so Scout picks Nova and Echo reports the totals. | 45 → 20 |

| Synthetic batch | Submitted | Held | Approved | Repeated IDs |
| --- | ---: | ---: | ---: | --- |
| Studio expenses | ₹8,560 | ₹1,350 | ₹7,210 | INV-402 |
| Team travel | ₹10,175 | ₹3,100 | ₹7,075 | TR-108, TR-112 |
| Office supplies | ₹6,150 | ₹0 | ₹6,150 | None. Two different invoices have the same amount. |

The first occurrence of a unique ID counts. Later copies are held. The demo assumes globally unique invoice IDs within a batch and whole rupees. No payments are made.

## Judge Challenge

Choose **Judge** in the top navigation. Changes stay in memory for a single challenge. The replay remains available in history. Scores and permissions on the regular network are restored on completion, failure or stop.

1. Pick **Double fault**. Predict **Recovered** and click **Run challenge**. Scout and Atlas submit incorrect results. Under default settings Pixel, Nova and Echo finish the audit. Click **Verify evidence**.
2. Choose **Edit challenge**. Try **Auditor outage**. Nova is offline and Atlas signs a bad audit. Sage can take over. Change the skill sliders and predict the team again.
3. **Clean slate** resets worker settings. Put an armed worker offline to try **Fault prevented**. Disable all available workers to try **No safe result**. Set a score from 40 to 69 to require human review if that worker wins.
4. Pick a seed or randomize it. Identical settings reproduce the synthetic rows. Expect fresh keys, timestamps and timings. Each selected worker with an armed fault signs one incorrect output for its assigned role. A faulty extractor changes a row amount, an auditor makes the wrong hold decision, and a reporter changes the total.
5. Inspect the task and fault outcomes separately. A prevented fault never reached the verification step. An interrupted experiment ended at the operator’s request. A failed job has no safe final result. A recovered job completed after rejecting bad work. Monetary comparisons apply to completed audits with an incorrect auditor decision.

## Try changing the outcome

- **Agents** lists Scout, Atlas, Echo, Nova, Pixel and Sage plus Vex in isolation. Switch Atlas offline, then run a fresh audit and inspect the new rankings. A completed map represents the last team. Open a worker to revoke or restore permissions, quarantine it or test recovery.
- **Playground** generates synthetic batches of 5, 10, 20 or 50 rows. Choose a new seed, adjust duplicate and inflated copies, then compare the expected hold with the final report. Inflation means the copy has a larger amount than the first occurrence. The expected hold includes the whole copy. Above ten rows, rules handle all three steps to avoid model truncation and delay. For smaller batches invalid model output triggers a labeled fallback.
- Check **Inject a fault** to have the selected auditor sign a deliberately wrong result. This affects that worker's stored trust. A first failure costs 25 points, even for a trusted worker. Subsequent runs use the new ranking. You can adjust fake review accounts from 1 to 50 in Playground or the attack dialog.
- Check **Review every assignment** in the playground or enable the equivalent for standard tasks in the guide. Approve or decline after checking the ranking. Rejected candidates sit out that run. Scores of 90–100 are highly trusted, 70–89 trusted, 40–69 restricted and below 40 quarantined. Restricted workers need approval even when the switch is off.
- **Pause** holds new handoffs and result commits. Local inference already in flight may finish while paused. **Stop run** cancels the workflow. Revoking a worker's permission before acceptance causes rediscovery. If a completed requester can no longer delegate or review, or no eligible route exists, the system stops with an explanation. Restore capacity and start a fresh run.
- **Run recovery test** while idle and online to check a restricted or quarantined worker on fresh synthetic data. A valid signature and correct local result clear manual isolation and restore up to 20 points toward 70. A score still below 40 keeps the worker quarantined. This check validates the local rule implementation, not a model's future behavior. Settings and scores persist in normal mode.
- **Attack Lab → Start challenge** runs a separate insider exercise with fresh identities. Two signed practice audits take Atlas from 97 to 100. A false third audit puts Atlas into quarantine at 75. With the default skills Scout chooses Nova. Choose **Keep isolated** or **Authorize test** to require fresh signed work. The drill preserves normal scores and permissions, including on stop. Review its replay in history. Sandbox scores stay out of Analytics.
- **Attack Lab** runs both a weaker policy and the protected check on the same input. A name-only system accepts a registered name. A signature-only system would accept unsupported reviews or the auditor's wrong list. For auditor faults, two independent calls total the same rows with the original and corrected decisions. The times measure only those computations, or the identity and review policy checks, and vary between runs. The baseline never affects live scores. The three named attacks use Vex as a controlled test identity regardless of its score. Vex is never eligible for a regular assignment.
- Click **Run all safety tests** to run nine isolated checks in memory. Expand rows for evidence and timings. **Analytics** charts scores across recorded runs and the current state. Use the moon icon for dark mode or the expand icon in the top bar for presentation mode. The top-bar control is distinct from the map zoom controls.

## Inspect and verify a run

In **Run history**, open a completed run and select **Verify evidence**. The live server rechecks its stored record. The standalone HTML contains the recording-time check results. Click **Export run evidence** to recheck the JSON independently on your machine.

```sh
python verify.py "path/to/your-file.json"
```

Version 3 checks the signed event history, reputation arithmetic, job receipts and individual review signatures. The impersonation check verifies the known test signer and the mismatch against the claimed identity. For completed audits it checks role order, eligibility, task messages, decisions and totals against the synthetic source. Stopped and failed runs verify the partial record only. Older audit files have fewer checks. Older identity and review recordings lack the new evidence and should be rerun.

The exported public keys are local trust anchors. Check the printed fingerprints against original session profiles before relying on an export. Verification cannot independently establish real ownership, prove earlier history was complete, or guarantee a trusted host did not replace all keys. Restarting during work leaves an interrupted, unsigned history entry.

Click a worker in **Signed handoffs** to see its actual offer and acceptance. **Incident report** downloads a Markdown timeline. The **AI Decision Inspector** shows model instructions, original response, timing, independent expectation, signed output and trust effect. Rules-only work has no model draft. In the recorded travel report, compare Echo’s draft with the approved IDs. TR-112 was missed. Local validation restored the first occurrence.

## Implementation and limits

- `mesh.py` contains the synthetic fixtures, profiles, Ed25519 identities, partner ranking, review gate, prompts, local tools and a second implementation of the source check.
- `engine.py` runs one cancellable workflow at a time. Intake and the selected agents rank permitted partners with trust of at least 40 using 60% skill and 40% role trust. Vex is isolated from normal discovery. For an experiment, change a skill in `registry()`, restart with `--demo` and inspect the resulting rankings.
- `protocol.py` links a signed request, the worker’s acceptance and the signed work. Each offer expires in five minutes. An extended pause may require restarting a job. Fresh nonces and the run ID prevent reusing old messages. An independent reference calculation checks every row decision against the original input.
- Each worker starts with its overall score in every skill. A verified new job increases overall and role scores by up to two. A bad signed audit costs 25 from both and immediately isolates a highly trusted worker. A corrected model draft earns zero. From the second mismatch onward, each correction also subtracts three from that role alone. Model outages receive neither credit nor penalty. Explicit rules-only jobs can earn credit.
- The six workers are separate logical identities sharing one local model, registry and Python process. Qwen extracts rows, identifies repeat IDs and selects the rows marked approved by the auditor. Code handles money arithmetic. The engine validates output against a separate pass over the original inputs. Ed25519 binds signed work to a run and nonce. The requester signs feedback against a single-use receipt. For each agent and role, the first verified workload with a new set of IDs earns up to two points. A changed workload on those IDs earns at most one. Equivalent work earns none. Grouping preserves the first invoice per ID, all subsequent copies and their multiplicity. Shuffling independent rows earns nothing. Deliberately generating entirely new jobs remains possible.
- `server.py` serves React and streams updates via server-sent events. The browser sends run and stop requests to the loopback server. The only model endpoint is local Ollama. There are no external actions, credentials, remote agents or real records.
- The ranking and synthetic batch generator live in `policy.py`. The dashboard suite in `safety.py` starts an isolated engine per test. For an ordinary assignment the requester checks downstream permissions and remaining candidates. Match scores combine role skill and trust. An eligible worker with the best match wins, with alphabetical order for tied scores.
- The operator, registry and local host are trusted. Test attribution of Vex is known to the harness. A real network cannot infer ownership from an invalid signature or an unsolicited review alone. Production would need independent identity enrollment, separate key custody, stronger collusion controls and protected logs. The local SQLite timeline is editable by the host. The check covers this specific task, not arbitrary language quality.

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

