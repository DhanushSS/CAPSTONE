# Signed evidence batches

Run from the `simulation` folder with Python 3.12 and the repository's optional `cryptography` dependency. Each batch needs a new output directory. Keep a **separate trusted copy** of the returned anchor. Verification never uses the adjacent `anchor.json` file as a trust source.

## Offline demonstration

```python
from pathlib import Path
from verdicttrace.paired import witness

folder = Path("example-run")
records = [{"event": 1, "action": "review"}, {"event": 2, "action": "allow"}]
result = witness.seal(folder, records)
trusted = result["anchor"]
assert witness.open_verified(folder, trusted) == records
```

The local worker signs in a separate process. Its temporary directory holds the private key and database only during the call. The output contains canonical records, queue entries, Ed25519 receipts and a convenience copy of the public anchor. Verification checks the count, original key, receipt signatures, sequence, content digests and chain tip before returning records to the caller. A successful check establishes consistency with the retained anchor. It cannot establish physical truth, the cause of missing data or independence from an administrator controlling the same machine.

## Optional second Mac

The remote option uses a previously configured, trusted SSH host alias with a known host key and noninteractive authentication. Use a dedicated account and an approved simulation batch. A remote worker **stores the full records** in its ledger. Allow access only to the intended researchers.

On that Mac, place the checkout at `$HOME/CAPSTONE` with its virtual environment at `$HOME/CAPSTONE/.venv`. In the dedicated account, initialize a fresh ledger and read its signing public key locally.

```sh
"$HOME/CAPSTONE/.venv/bin/python" -I \
  "$HOME/CAPSTONE/simulation/verdicttrace/lab/vault_worker.py" \
  "$HOME/.verdicttrace/paired" </dev/null
```

Record the printed `public_key` through a trusted separate channel. The host key authenticates the SSH endpoint. The Ed25519 public key pins the evidence signer. The writer compares the announced key to the pin before sending the first record. The fixed command uses a single ledger for one ordered batch and its retries. Use an independently provisioned ledger and pin for a different batch. Keep the remote ledger and private key out of published results.

On the writer, `pin` is the 64-character lowercase hex public key. Preparing the queue is local. Save its returned ticket independently before attempting the relay.

```python
expected = witness.queue(folder, records, pin)
# Relay only when the approved peer is reachable.
result = witness.relay(folder, expected, host="witness-mac")
trusted = result["anchor"]
assert witness.open_verified(folder, trusted) == records
```

If disconnected, retain the outbox and retry `relay` with the same trusted ticket. The signer permits exact retries and rejects conflicting sequence reuse. A missing response leaves the batch pending. Investigate identity or consistency failures before retrying. An unfinished batch has no verified anchor. The queue is intended for modest, single-writer batches of JSON objects up to 1 MiB each.

## Reproduction

```sh
python3 -B -m unittest discover -s tests -p 'test_paired_witness.py' -v
```

Tests substitute local processes and mocked pipes for SSH. They cover a lost acknowledgment after the second durable commit, reconnect, duplicate replay, missing or changed records, invalid host aliases and pin rejection. A real two-computer trial remains separate.
