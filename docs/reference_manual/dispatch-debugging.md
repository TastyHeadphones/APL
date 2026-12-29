# Carry an admission decision into Astra DBG

[Manual](README.md) · [Interactive case](../programming_guide/dispatch-debugging.md) · [Resource model](../compiler/resource-admission.md) · [Astra DBG](../compiler/astra-dbg.md)

## Validate the final candidate

1. Pin the entry, binary and instrumentation revision, target, resource generation, scheduling domain and concrete queue. Resolve the required peer set and its communication dependencies.
2. Intersect the [eligible units](../compiler/resource-admission.md#hardware-resource-enable-masks). Check capabilities and exact requests. For migration, recheck every payload mapping against the new destination and the original authority.
3. Compute charges in the target's units with checked arithmetic. Include padding, spills and debug allocations. For a positive per-group charge Q and available bytes B, `floor(B / Q)` is an upper bound. A zero demand on this pool adds no such bound. Other constraints still apply.
4. Compare the bound to the required peers. Check scheduling and progress independently. For a hard requirement, unresolved evidence cannot authorize launch. Report a known failure even if other evidence is missing.
5. Acquire commitments under the same generation and variant or retry validation. Bind them to completion. Validate the result of a failed commit before selecting a fallback. Never submit twice because the first acknowledgment was lost.
6. Publish the evidence for the decision. Keep prior decisions immutable across subsequent queries, generation changes and debug edits.

## Short record for a rejected attempt

```json
{
  "dispatch": 1024,
  "queue": "compute0",
  "submission": 41,
  "generation": 1,
  "variant": "probe18",
  "stage": "admission",
  "status": "rejected",
  "execution_started": false,
  "resource": "shared_local_bytes",
  "available": 65536,
  "base_per_group": 32768,
  "probe_per_group": 1024,
  "granule": 1024,
  "charge_per_group": 33792,
  "memory_upper_bound": 1,
  "required_groups": 2,
  "requirement": "@requires_concurrent_residency(2)"
}
```

A full response links to the exact requirement, manifest, pool, variant and intervention. The prompt and programmatic client should agree on units and evidence. This partial record explains the capacity rejection. There is no execution time, instruction trace or observed wait cycle for this attempt.

## Regression cases

| Change | Expected evidence or behavior |
| --- | --- |
| Original 32 KiB group, missing scheduler guarantee | Two groups fit by memory. Admission remains unresolved. |
| Increase demand to 1,025 bytes per group on a 3,072-byte pool with a 1,024-byte granule | Two groups need 4,096 bytes. Reject even though the sum of payloads fits. |
| Two clients observe the same free bytes | At most one can reserve the full pool |
| Commit a token to a different binary or another pool | Reject and account for the original claim |
| Reconfigure with an outstanding completion | Protect the old generation through verified release |
| Edit a variable after its value was copied to a command buffer | Check actual value flow before claiming a changed submission |
| Ask for an absent record or a trigger's overwritten prehistory | Indicate missing evidence, never invent a cause |
| An index check disappears while the variable remains live | Explain the check proof separately from variable location |

Run the [admission experiment](../../experiments/README.md#dispatch-admission) for the synthetic scheduling cases. Use a real scheduler and event stream to validate progress, capture fidelity and the intervention timeline.
