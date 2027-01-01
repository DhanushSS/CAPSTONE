# Timing checks for isolated bench exports

Run from `simulation` with Python 3.12. The checker only reads a static export folder and prints JSON. It has no device, network, actuation or model-training interface. Its self-test creates and discards a temporary synthetic folder.

```sh
python -B -m verdicttrace.paired.bench_intake --self-test
python -B -m verdicttrace.paired.bench_intake /path/to/export
python -B -m unittest discover -s tests -p 'test_paired_bench_intake.py'
```

The synthetic fixture contains one six-second observation window. The checker matches 30 of 30 V2X observations to 60 CAN samples, with a 4 ms 95th-percentile absolute skew and a 7 ms combined timing guard. These numbers describe a software test only.

## Export contract

Use one isolated session per folder, with one CAN clock, one simulator clock and a third common reference clock. Keep timestamps in integer milliseconds relative to fixed origins in each clock domain, between 0 and 10,000,000 inclusive. Export each device's acquisition and receipt times in that device's own domain. Split sessions at resets or wraparound. The four input files must be regular UTF-8 files up to 32 MiB each. The checker ignores unrelated files. Keep answer keys outside the observation files.

**capture.json** contains one compact line with exactly these fields.

```json
{"schema":"paired-bench-v1","capture_id":"example","origin":"synthetic_fixture","reference_clock":"host","can_clock":"bench","v2x_clock":"sim"}
```

Use `esp32_lab_with_simulated_v2x` only for an actual isolated ESP32 recording with a simulated counterpart. The origin is a declaration. Capture IDs, clock names, actor names and case IDs use 1–40 ASCII letters, digits, hyphens or underscores. Clock identifiers must be distinct.

**anchors.jsonl** records at least three synchronization markers per device clock. Each marker should come from an independent timing observation, without using signal peaks, class labels or alerts to choose the alignment. Both sets must refer to the same elapsed reference clock. Timestamps must increase strictly per device in both domains. Each `uncertainty_ms` value is a positive integer from 1 to 10,000 describing the estimated marker timing uncertainty in the common clock.

```json
{"clock":"bench","device_ms":1000,"reference_ms":10000,"uncertainty_ms":1}
{"clock":"bench","device_ms":4000,"reference_ms":13001,"uncertainty_ms":1}
{"clock":"bench","device_ms":8000,"reference_ms":17000,"uncertainty_ms":1}
{"clock":"sim","device_ms":2000,"reference_ms":10000,"uncertainty_ms":1}
{"clock":"sim","device_ms":5500,"reference_ms":13501,"uncertainty_ms":1}
{"clock":"sim","device_ms":9000,"reference_ms":17000,"uncertainty_ms":1}
```

**can.csv** and **v2x.jsonl** use the existing [laboratory decoder](../io.py). The CAN CSV header is `case,tx_ms,seen_ms,actor,lane,can_id,data`. The decoder accepts only the artificial eight-byte lab format. The V2X file has one object per line with exactly `case`, `tx_ms`, `seen_ms`, `actor`, `lane`, `x_cm`, `speed_cms` and `accel_cmps2`. Use a common case ID for each window and one consistent actor and lane in each case. Each acquisition timestamp must be unique within its stream. Every receipt must follow or coincide with acquisition and remain within the clock anchors. The intended window length is six seconds, with CAN at 10 Hz and V2X at 5 Hz.

## How the checker decides

For each device, the first and last markers determine a linear map to reference milliseconds. All interior markers check the map independently. The empirical guard sums the larger endpoint uncertainty, the largest interior absolute residual plus its marker uncertainty, and half a device tick converted to reference time. The two devices' guards add. This margin is a screening heuristic. It cannot rule out clock excursions between markers or establish timing provenance.

| Check | Exploratory acceptance threshold |
|---|---|
| Absolute clock drift | At most 2,000 ppm per clock |
| Marker coverage | At least 6 seconds per clock, gaps at most 5 seconds |
| Combined guard | At most 12 ms |
| Acquisition span per case | At least 4.5 seconds per stream, gaps at most 500 ms |
| Sample counts per case | At least 40 CAN and 20 V2X |
| Pairing | Absolute aligned difference plus combined guard at most 40 ms |
| Coverage per case | At least 90% of V2X observations have a unique pair |

Pairing compares acquisition times. Exactly one candidate on each side must lie within 40 ms plus the combined guard. Ambiguous alternatives disqualify the pair. Clock problems suppress all pairing. Identity mismatches suppress pairing for that window. The reported p95 uses the nearest-rank statistic over accepted pairs, before adding the guard. A missing stream leaves timing unresolved.

Exit 0 means every case passes these timing screens. Exit 1 requests review and includes issue codes. Exit 2 indicates malformed or inaccessible inputs. The checker emits SHA-256 digests for the four files and sets `provenance_verified` to false even on a passing hardware declaration. Retain original exports and independent acquisition records. A passing result establishes neither hardware authenticity nor detector performance.
