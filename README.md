# SoftAgent Report Recovery

An agent buys a research report. The worker quits after the provider commits the purchase. What should the replacement worker do?

**Inspect the existing receipt and report before handing the result to a downstream analyst.** A missing result is never an instruction to buy again. This is a one-order engineering demonstration with a synthetic provider, a fixed approval fixture and a simulated clock. No wallet, production data, live transaction or financial service is involved.

**What this proves:** a replacement worker can recover a paid report from the
existing receipt and report after its predecessor vanished, with one simulated
purchase, one release and no repeat purchase. Everything is synthetic.

**Runtime:** Node.js 22+ and Python 3.10+. No installation is needed.

**Quick start (from the folder containing this file):**

```bash
python -B demo.py          # the local exercise: one commit, one handoff, eight held variants
node --test test.mjs       # adapter and recovery checks
python -B -m unittest -v   # controller tests against a local stand-in
```

## Where this sits: the three layers

| Layer | What it decides | Public artifact |
|---|---|---|
| 1 · **SoftAgent** | intent → policy → approval → execution → verification; `UNKNOWN` / `HOLD` goes to a person, only a pass runs once | **this repository** and `softagent-examples` |
| 2 · **SoftLedger** | limits, budget reservation, idempotent kill switch, ledger, reconciliation — and the neutral verification core | `softledger-verify` |
| 3 · **PayChain v2** | the settlement rail and the shared receipt envelope (`x402 · MPP · A2A · UCP`); on top sits **SoftCard**, the corporate card for AI agents | `paychain-receipt-adapter` |

**SoftAccess** is the browser review surface that picks which verification a
developer session may run and blocks paid fallback. This repository is a layer
1 (SoftAgent) example: it holds the recovery decision and delegates every check
to the public Verification Core vendored in `vendor/`. It holds no key, wallet,
private SoftAgent runtime or customer data.

## Live sandbox result — recorded snapshot, December 14, 2026

We ran the Node workers in a single Archil sandbox with one virtual CPU and 1 GiB of memory. The recorded run used the official Archil CLI to manage the VM and the same exercise and workers provided here. We stopped the VM, started it again and recovered from the root disk without restoring the receipt from the host. One simulated purchase produced one release and no repeat purchases. All eight altered examples were held. The sandbox was removed after verification.

The video displays the recorded event stream in the project viewer. The remote infrastructure was real. The merchant, money and transaction were fixtures. The Python SDK path below is an alternative controller. Its lifecycle was tested against a local stand-in.

## Run on a laptop

Use Node.js 22+ and Python 3.10+. Run from the folder containing this file. No installation is needed for the exercise or tests.

    python -B demo.py
    node --test test.mjs
    python -B -m unittest -v

Look for a single commit, one handoff, zero additional purchases and eight held variants. The JSON stream marks the mode. The concurrent test launches eight purchase contenders and then eight recovery contenders. The adapter tests replace the remote service with a temporary directory and real local Node processes.

## Why the storage boundary matters

1. The fixture authorizes one operation for USD 12.50 and pins a report digest. The purchase worker publishes the simulated provider record and exits with code 75. Its caller cannot use a normal response to continue.
2. A replacement process reads that record, checks the merchant, operation, tool, run and delivered bytes, then asks Verification Core to bind a fresh receipt to the amount, currency and transaction. Missing, malformed or mismatched evidence stops the workflow.
3. A verified worker claims the local handoff marker. A second worker recognizes the trace and does not release the same report twice. The saved marker records a decision, not acknowledgement from an external consumer.
4. The audit mutates copies in memory. A wrong transaction, amount, currency, stale receipt, wrong merchant, damaged report, missing receipt and unrelated run must all stop.

The practical use case is a research agent resuming a paid report request after its process has vanished. The new work is the two-worker experiment, storage protocol, simulated interruption, decision viewer and fault tests. The [public Verification Core](https://github.com/minikwave/verification-core) supplies the actual verification functions. Its three unmodified JavaScript files, MIT notice and upstream blob IDs are in `vendor/` (see [THIRD_PARTY_NOTICES.md](./THIRD_PARTY_NOTICES.md)). There is no private runtime in this package.

## Standards the pattern follows

The checks are the same rules the chain-agnostic
[`@softledgers/verify`](https://github.com/minikwave/softledger-verify) core
implements as standalone functions. This repository vendors an older
Verification Core snapshot (December 14, 2026) and does not import the npm
package, so the table names the rule rather than a module call.

| Pattern here | Standard / module it mirrors |
|---|---|
| Missing, malformed or mismatched evidence stops the workflow with `HOLD` | WIMSE receiver verdict (`wimse-receiver-verdict`): absent or unknown evidence is `NOT_EVALUABLE` — neither an allow nor a final refusal |
| An expired proof stops the workflow and is listed separately from a wrong amount | `STALE` is its own state, not a refusal on the merits; the proof must be re-obtained |
| One purchase, one release: a second worker recognises the trace and does not release the same report twice | WIMSE attempt receipts (`wimse-attempt`): one attempt, one use, one effect; a retry returns the stored record |
| The saved handoff records a decision, not an acknowledgement from an external consumer | SoftLedger finality (`softledger-finality`): a recorded decision is distinct from downstream acknowledgement |
| A transaction is bound to amount, currency, merchant and operation before it counts | x402 Settlement Reference §5.3.3 (`x402-settlement`): exact comparison, no normalization; MPP expected-recipient binding (`mpp-binding`) |

## Boundary and license

This repository is a one-order engineering demonstration. The merchant, money
and transaction are fixtures; the production gaps are in "Limits worth testing
before production" below. No license file covers this repository's own code
yet — reuse terms await the maintainer's license decision. The vendored
Verification Core files keep their own MIT notice (`vendor/LICENSE`).

## Archil integration

In Archil mode the controller creates one disposable sandbox and uploads only the allowlisted JavaScript, module metadata and license. The first worker writes into /opt/receipt-lab/order on the sandbox root disk. The controller stops the VM, starts the same sandbox again and launches a new worker. It does not re-upload the order or receipt. The fresh process must recover from storage after losing memory. The controller then performs the replay and negative checks before stopping and deleting that newly created sandbox. No existing sandbox is selected.

The default demo uses separate local processes in one temporary directory. A LOCAL result cannot establish remote persistence. For an authorized live rehearsal, check service terms, quota, compute and storage charges first. Install archil==0.27.0 on the controller only and configure ARCHIL_API_KEY through your local secret manager. Never send the key to the sandbox or put it in a file for publication.

    python -B demo.py --archil-one-new-sandbox

This opt-in command may incur charges. The sandbox request is one virtual CPU, 1 GiB and a 600-second TTL. A TTL is not a spending guarantee. Confirm that the emitted name is removed in the console even after an interruption or API error. If cleanup or launch is uncertain, stop and inspect that sandbox before any retry. The adapter expects exclusive file creation and same-directory hard links. A failed storage operation is an unsuccessful exercise.

[Sandbox lifecycle](https://docs.archil.com/compute/sandboxes/introduction) · [Pricing](https://archil.com/pricing)

## View the event stream

Optional Python Pillow and local TrueType fonts. Use a new output directory. With FFmpeg installed, append --ffmpeg ffmpeg to the viewer to record its panels.

    python -B demo.py | python -B desk.py panels

## Limits worth testing before production

The trusted directory stands in for the provider and a durable decision record. The synthetic authority and expected digest are known ahead of time. A production integration would need an independently authenticated provider read, durable authorization and revocation checks, a real clock, per-operation storage, a transactional outbox and downstream acknowledgements. This exercise does not establish distributed exactly-once delivery, real settlement or resistance to a malicious storage owner.
