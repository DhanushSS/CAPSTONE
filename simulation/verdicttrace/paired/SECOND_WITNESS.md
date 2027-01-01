# GhostTrace second witness

This tool checks an existing paired run against its original checkpoint, then queues the **same ordered records** for a second signing key. A normal run includes a manifest of 20 artifact hashes and 80 sampled events. The second witness retains these 81 JSON records, including the manifest. Raw telemetry files stay on the writer. A separate signing key alone cannot establish that two independent machines witnessed an event.

## Rehearse on one computer

Run from the kit's `simulation` directory using Python 3.12 with `requirements-signed.txt` installed. The example assumes the original sample is in `../sample`. Substitute a fresh run and its matching checkpoint when working from a checkout. Choose new paths for the queue and signer ledger.

```sh
PY=.venv/bin/python
MOD=verdicttrace.paired.second_witness
RUN=../sample
ORIGINAL=../sample.checkpoint.json
STORE="$HOME/.verdicttrace/second-witness-demo"
"$PY" -B -m "$MOD" rehearse "$RUN" runs/copy --checkpoint "$ORIGINAL" --store "$STORE"
"$PY" -B -m "$MOD" verify "$RUN" runs/copy --checkpoint "$ORIGINAL" --anchor runs/copy.checkpoint.json
```

The rehearsal opens a local signing process with a fresh, persistent private directory. It discards the second acknowledgement after commit and closes the process. A new process checks the stored prefix, retries the unacknowledged record and completes the ledger. The first session leaves one local receipt at the default interruption point. Use `--stop 5` on a fresh rehearsal to lose receipt five instead.

The expected sample result has `matching_records=81`, `matching_events=80`, `prior_receipts=1`, `simulated_lost_ack=2` and `transport=local-rehearsal`. This exercises process restart and durable replay on one computer. No network outage or separate-machine trial is claimed.

Keep the signer directory private. Never distribute its signing key or ledger. If the writer stops after saving the ticket, resume with the existing store and queue.

```sh
"$PY" -B -m "$MOD" resume "$RUN" runs/copy --checkpoint "$ORIGINAL" --store "$STORE"
```

## Checkpoint handling

The queue contains a local outbox, receipts and a convenience anchor. The adjacent `runs/copy.ticket.json` binds the original checkpoint, second public key, transport, record count and batch digest. Retain this ticket and both checkpoints independently from the queue. A successful relay creates `runs/copy.checkpoint.json` only after checking signatures and matching the original ordered records. Offline verification accepts an externally retained anchor and checks both evidence chains without the signing processes.

Bundled or adjacent files provide a consistency check. For stronger provenance obtain the original checkpoint through a trusted channel, protect the second checkpoint after creation and confirm public keys out of band. Missing files, stale checkpoints and content conflicts require investigation. A failed check alone cannot establish tampering. The tool uses a single writer and one ledger per batch.

## Optional second machine

Use [the witness setup](WITNESS.md) on a separately administered test Mac. Confirm permission to copy the records, pin the signer's public key from that computer and configure the host key before starting. The relay accepts a dedicated literal `Host witness-mac` stanza with an explicit `HostName` in the writer's `~/.ssh/config`. Use the actual approved alias if it differs. Wildcards and entries available only through included config files do not satisfy this preflight.

Set `PIN` to the second signer's lowercase 64-character public key. Preparing a **new** queue is offline.

```sh
"$PY" -B -m "$MOD" queue "$RUN" runs/remote --checkpoint "$ORIGINAL" --pin "$PIN"
```

Only the following relay command authorizes transfer. It sends the full signed batch contents to the configured host. Repeat the same command after a connectivity interruption with the same ticket, signer and ledger. A completed retry checks existing receipts. Investigate key or evidence mismatches before retrying.

```sh
"$PY" -B -m "$MOD" relay "$RUN" runs/remote --checkpoint "$ORIGINAL" --pin "$PIN" \
  --ssh-alias witness-mac --authorize-remote-copy
"$PY" -B -m "$MOD" verify "$RUN" runs/remote --checkpoint "$ORIGINAL" \
  --anchor runs/remote.checkpoint.json
```

Local regression tests replace the SSH transport with a local worker. They never open a network connection.

```sh
"$PY" -B -m unittest discover -s tests -p 'test_paired_second_witness.py' -v
```
