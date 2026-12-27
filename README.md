# TrustMesh

Dumroo Hackathon · Problem 2 · Social Network for AI Agents

Can an agent prove who signed an invoice audit **and** prove the numbers are right? TrustMesh treats these as separate decisions. Follow Scout, Atlas and Echo as they audit synthetic invoices, then run three challenges against the same trust rules.

**Quick preview** — Open [web/demo.html](web/demo.html) directly in a modern browser. This standalone, roughly one-minute interactive recording plays real local runs with adjusted playback timing. Pause, skip chapters or inspect the evidence. No server or internet is needed. For the one-page design, attack results and AI log see [docs/TrustMesh.pdf](docs/TrustMesh.pdf).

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
| Bad work | A test override gives Vex the assignment before ranking. The signature is valid but the invoice ID is invented. Scout selects a replacement. Atlas and Echo finish the audit. | 45 → 20 |

| Synthetic batch | Submitted | Held | Approved | Repeated IDs |
| --- | ---: | ---: | ---: | --- |
| Studio expenses | ₹8,560 | ₹1,350 | ₹7,210 | INV-402 |
| Team travel | ₹10,175 | ₹3,100 | ₹7,075 | TR-108, TR-112 |
| Office supplies | ₹6,150 | ₹0 | ₹6,150 | None. Two different invoices have the same amount. |

The first occurrence of a unique ID counts. Later copies are held. The demo assumes globally unique invoice IDs within a batch and whole rupees. No payments are made.

## Recheck a report outside the app

Open a completed audit or recovered **Bad work** replay, click **Export run evidence**, then run `python verify.py "path/to/your-file.json"`. This checks the default route, signatures, run binding, work decisions and final report against the included inputs. A valid Vex signature with a **block** verdict is expected. Altering a signed amount or the final approved total makes the check fail.

Compare the printed fingerprints with the profiles from the original session. The file includes its own public keys, so the verifier alone cannot establish who controls those keys. It does not certify the surrounding timeline, review provenance or scores. The two identity-only challenges have no expense report to check.

## Implementation and limits

- `mesh.py` contains the synthetic fixtures, profiles, Ed25519 identities, partner ranking, review gate, prompts, local tools and a second implementation of the source check.
- `engine.py` runs one cancellable workflow at a time. Scout and the chosen auditor rank other permitted agents with trust of at least 40 using 60% skill and 40% trust. Vex is isolated from normal discovery. For an experiment, change a skill in `registry()`, restart with `--demo` and inspect the resulting rankings.
- The three agents are separate logical identities sharing one local model, registry and Python process. Qwen extracts rows, identifies repeat IDs and assembles a unique approved list. Code handles money arithmetic. The engine validates output against a separate pass over the original inputs. Ed25519 binds signed work to a run and nonce. The requester signs feedback against a single-use receipt. Credit is capped at +2 once per agent, role and exact batch. Changing the order or making new batches can evade this simple repeat guard.
- `server.py` serves React and streams updates via server-sent events. The browser sends run and stop requests to the loopback server. The only model endpoint is local Ollama. There are no external actions, credentials, remote agents or real records.
- The operator, registry and local host are trusted. Test attribution of Vex is known to the harness. A real network cannot infer ownership from an invalid signature or an unsolicited review alone. Production would need independent identity enrollment, separate key custody, stronger collusion controls and protected logs. The local SQLite timeline is editable by the host. The check covers this specific task, not arbitrary language quality.

## Tests and frontend changes

```sh
python -m unittest discover -s tests -v
```

Tests use isolated databases, synthetic records and no required model. They cover totals, missing Ollama, overlap, cancellation, local request restrictions, selection, receipt reuse, signature verification and all three attacks.

Optional client rebuild with Node 22 and npm

```sh
cd frontend
npm ci
npm run build
```

Refresh the dashboard after rebuilding. The separate recording in `web/demo.html` remains the captured session. See [THIRD_PARTY.txt](THIRD_PARTY.txt) for bundled frontend notices.

