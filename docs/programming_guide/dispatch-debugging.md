# Find out why a GPU dispatch was refused

[Guide](README.md) · [Astra DBG](../compiler/astra-dbg.md) · [Compiler view](../reference_manual/dispatch-debugging.md) · [Experiment](../../experiments/README.md#dispatch-admission)

Two groups must cooperate on one scheduling unit. The original shader requests 32 KiB per group from a 64 KiB local pool. A debug probe adds 1 KiB per group. The driver rejects the instrumented variant. How do you find the cause?

## Ask for the admission record

From the repository root, run the **Python reference model**. No GPU or installed debugger is needed.

```sh
python3 experiments/dispatch_admission.py why dispatch 1024
```

```text
rejected (probe18, generation 1)
local bytes per group = 32768 + 1024 before rounding, 33792 charged
memory upper bound = 65536 // 33792 = 1
required peers = 2
@requires_concurrent_residency(2) exceeds local memory
```

The probe costs 2,048 bytes across the pair. Only one group fits. This command explains a decision **before launch**. There are no runtime stall samples for this attempt.

## Inspect the same record interactively

Start `python3` in the repository root. The model exposes a small subset of the [proposed query interface](../compiler/astra-dbg.md#one-session-two-interfaces).

```pycon
>>> from experiments.dispatch_admission import debug, Domain, Pool, ORIGINAL
>>> decision = debug.explain_dispatch(1024)
>>> decision.status, decision.required_groups, decision.memory_upper_bound
('rejected', 2, 1)
>>> print(debug.why(999))
unknown (no recorded admission decision)
>>> pool = Pool(Domain(guaranteed_peers=None))
>>> original = pool.query(ORIGINAL)
>>> original.memory_upper_bound, original.status
(2, 'unknown')
```

Removing the probe restores capacity. This second, hypothetical domain lacks a peer guarantee. You still need evidence that the required groups can run together and make progress. A query also leaves the capacity free for others to reserve.

## Choose a repair

- Collect existing driver events or use a lower-cost probe. Recheck the **final** instrumented variant before replacing the old one.
- If the algorithm allows another schedule, verify its communication, ordering and lifetime obligations separately. A hard simultaneous residency requirement still applies wherever declared.
- If the original variant already failed, inspect the queue, eligible units, existing commitments and progress guarantees before changing the shader.

For a problem that occurs only on one frame, narrow the [capture filter](../compiler/configuration.md#application-specific-profiles) to the workload, submission and command occurrence. Compare the selected binary, runtime resources and intervention history with the original. Mark missing information as unknown.
