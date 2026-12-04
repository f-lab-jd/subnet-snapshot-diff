# Subnet Snapshot Diff

Compare membership and validator permits between two finalized blocks on Bittensor Finney. A UID is a slot within a subnet. The tool separately reports a slot taken by another hotkey and a continuing hotkey that moved to another slot.

## Run locally

Python 3.10 or newer is required. The recorded example, local UI, and tests run without network access or third-party dependencies.

```sh
python3 snapshot_diff.py replay
python3 -m unittest -v
python3 serve.py
```

Open `http://127.0.0.1:8766/`. Select **Replay verified data** to return to the captured Finney example. **Simulate a missing permit** deliberately suppresses one permit in memory, highlights it as **Unknown**, and disables evidence export for that view. Select **Download evidence JSON** in a live or replay result to save the same data shown by **Inspect evidence JSON**.

For a fresh read from the public Finney archive, install the pinned dependencies. No API key, wallet, or signing is required. Start the local server with the same virtual environment to use **Compare live** in the browser.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python snapshot_diff.py live 1 9592562 9642956 --check-storage --save-snapshots refreshed.snapshots.json
.venv/bin/python serve.py
```

The CLI accepts either heights or canonical block hashes. The browser's **Cross-check against chain storage** option and the CLI's `--check-storage` option compare every hotkey and permit against the corresponding storage entries. The app binds only to loopback. If port 8766 is busy, pass `--port 8768`.

## Verified Finney example

| | Earlier | Later |
| --- | --- | --- |
| Height | 9,592,562 | 9,642,956 |
| Block hash | `0x9f208429266feb2480d55105f100cd7f9c1977fd488b3ef852dfad868051aa22` | `0x6d646ea38e435aa5027cfcafbf205f701813a6431c87f4b39977ead02f2dfe8a` |
| NetUID | 1 | 1 |
| UID rows / official count | 256 / 256 | 256 / 256 |
| Validator permits true / false / unknown | 10 / 246 / 0 | 10 / 246 / 0 |

Across the two snapshots, 55 hotkeys enter, 55 leave, 58 occupied UIDs change hotkey, and three continuing hotkeys move to a different UID. One continuing hotkey, `5DPhsT8oKLYskJrR8q82DJJPSQymuuJwDu6ihqQbboVF5sv4`, moves from UID 58 to UID 153. No permit changed for hotkeys observed in both snapshots. Changes that occurred and reverted between the two blocks are outside this comparison.

[Recorded snapshots](finney-subnet-1.snapshots.json) · [Recorded live diff](finney-subnet-1.diff.json)

## Evidence rules

- The public archive reports the finalized head and resolves canonical hashes for the requested blocks. At each hash, the tool requires a stored `SubtensorModule.SubnetworkN` value. The metagraph's row count and the official member count must agree.
- Schema 2 snapshots retain the per-block member count, its storage source, and its block hash. Replays check all rows against that block's own count before producing a result. A different recorded count at the next block is valid. Missing rows, an absent count, or evidence copied from a different block cause an error.
- Schema 1 files lack per-block count evidence and cannot be replayed by this version. Recapture their original two blocks using the live command above. An offline replay checks the saved evidence structure and makes no new RPC calls. The provenance of the saved count relies on the recorded archive query.
- A missing permit is `null`. It is excluded from the known true and false counts and from permit transitions. A known denial is `false`. Any unknown permit makes that block's full storage cross-check incomplete, while the verified membership count and the other block's result remain available. A saved unchecked block stays unchecked. The test suite exercises both snapshots through the CLI and the loopback web endpoint.

[Finney public archive](https://www.bittensor.com/docs/guides/running-a-node) · [Metagraph fields](https://guides.learnbittensor.org/subnets/metagraph) · [Subtensor storage definitions](https://github.com/RaoFoundation/subtensor/blob/main/pallets/subtensor/src/lib.rs)
