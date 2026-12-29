# Astra DBG and evidence-based debugging

[ASC diagnostics](diagnostics.md#asc-runtime-diagnostics) · [ASIL queries](profile-lowering.md#asil-snapshots) · [Interactive walkthrough](../programming_guide/dispatch-debugging.md) · [Reference cases](../reference_manual/dispatch-debugging.md)

> A debugger should explain not only what happened, but also why it happened, whenever sufficient evidence is available.

**Tooling proposal.** Astra DBG extends the ASIL query model to a stopped program, an admission decision or a capture. A command prompt and a Python-style client should project the same evidence. The command language, API transport and recording formats remain open. The [Python experiment](../../experiments/README.md#dispatch-admission) exercises the decision logic only.

## One session, two interfaces

First select an image, variant, device, queue, submission, command buffer generation and event. Resolve short IDs only within that selection. Ask for disambiguation if several records match. Keep an immutable snapshot across related queries. Distinguish the code running on the device from a proposed replacement.

```text
(astra-dbg) why dispatch 1024
Rejected before launch                     D1024
Variant                                    probe18
Required peers on one unit                 2
Available local bytes                      65536
Original bytes per group                   32768
Instrumentation bytes per group            1024
Final charge per group                     33792
Memory upper bound on resident groups      1
Failed requirement                         @requires_concurrent_residency(2)
```

The command reports a failed admission predicate. It has no execution trace for this rejected dispatch. For the original variant the bound is two. Ask for the driver's commitment before concluding that launch is legal. See the [capacity calculation](resource-admission.md#progress-and-concurrent-residency).

```text
>>> decision = debug.explain_dispatch(1024)
>>> decision.status
"rejected"
>>> decision.required_groups, decision.memory_upper_bound
(2, 1)
>>> debug.get_resource_usage(1024)
>>> debug.get_contract_violations()
>>> debug.get_intervention_history()
>>> debug.get_optimization_reason("E17")
```

The last four calls illustrate follow-up requests. Return links to the matching symbol, AIR operation, requirement, chosen rule, units, input values, origin, revision and event evidence. A client can follow those links lazily using [semantic queries](../../README.md#demo-4--expand-only-what-the-task-needs). Scope the resource answer to estimates and admission charges when no execution occurred.

| Proposed prompt | Minimum useful evidence |
| --- | --- |
| `why placement read_sample` | Attribute, candidate regions, final linked address and constraint that decided the placement |
| `why alignment samples` | Type alignment, object guarantee and actual binding if known |
| `why inlined calculate_position` | Call site, optimization decision, variant and retained source map |
| `why spilled register_32` | Function, live interval, allocation log and spill site |
| `why unavailable unit_3` | Logical identity, effective masks, generation, commitments and permitted reason |
| `why stalled dispatch 1024` | A submitted operation, wait state and available dependency events |
| `why optimized_out index` | Variable location history or proof that storage was eliminated |
| `why bounds_check data[index]` | Access location, value range, extent and check disposition |

A diagnostic such as `unknown — register allocation log unavailable` is a complete answer when evidence is missing. Distinguish missing, stale, ambiguous, redacted and unsupported data. Never manufacture a cause from an occupancy estimate or infer a deadlock from a long wait. Report the allowed explanation even when some details must remain private.

## Bounds evidence and intervention

```text
@range(0u32..=255u32)
var index: u32 = read_channel()
let value = data[index]
```

The snippet runs inside a function. Assume a live `Array<u32, 256>` and successful initialization under the declared invariant. The compiler may prove the access is in bounds. The variable may still occupy a register. A debug write of 1,000 would break the proof if this value reaches that access. Editing a source binding after its value has already been copied into a command descriptor may have **no** effect on that command.

| Intervention | Examples | Response |
| --- | --- | --- |
| Observation | Read a retained record or stop execution | Mark timing effects. A side-effecting MMIO read requires separate authority and handling. |
| Instrumentation | Add logging, counters or a probe | Identify the variant. Recompute resource use, admission, affected proofs and timing validity. |
| Contract-preserving modification | Set a live index to an in-range value | Check mutability, actual location, loans, aliases, synchronization and dependent assumptions before applying. |
| Unrestricted modification | Request a value outside the declared invariant | Reject in a contract-preserving session. A separately authorized mode must identify lost guarantees and cannot bypass platform policy. |
| Code replacement | Install a rebuilt shader or function | Check ABI, interfaces, stack, placement, resource limits, permissions, pending users and progress before activation. |

Record each request and its disposition, affected object or region, old and new revisions, operation sequence, effective boundary, observed versus predicted effects and checks invalidated or renewed. Respect redaction policy. If the implementation cannot re-establish a required invariant, refuse normal resumption, restart from a valid state or use a permitted debug variant. Marking a proof stale cannot make unsafe execution valid.

For code replacement, stage and verify the candidate while keeping the old variant valid for outstanding users. Publish the new variant at a defined safe boundary. A failed replacement must not mislabel old in-flight work as having used the candidate.

## Selective capture

Start with a narrow [application filter](configuration.md#application-specific-profiles). Identify an API, workload, build, pipeline, shader stage, queue, submission and command occurrence. A reused command buffer may generate many executions. An indirect command can have multiple child draws. Preserve the parent and occurrence IDs. A numeric draw or dispatch ID alone need not be globally unique.

Capture only authorized data. Possible records include AL and ASIL references, AIR stages, emitted ISA or device IR, shader revisions, descriptor summaries, launch dimensions, register pressure, spills, local memory, timing and interventions. Distinguish compiler estimates, runtime commitments and observed counters. The presence of a debug symbol does not imply availability of optimized state, raw code or resource contents.

### Resource event capture

Trigger on a parameter-buffer overflow, a partial render, a spill threshold, a rejected reservation, a generation change or a slow frame. An illustrative policy retains two prior frames in a bounded ring, freezes the matching frame and collects one following frame. On a trigger at frame 80 the desired interval is 78 through 81. If recording began at 79, label 78 unavailable. An event-only trigger cannot reconstruct an earlier buffer snapshot that was never recorded.

Bound memory, transfer cost, processing time and retention. State how concurrent triggers, dropped events, ring wrap, inaccessible data and clock domains affect completeness. Include instrumentation bytes and work in [admission](resource-admission.md). A capture may change scheduling, timing or the binary. Recheck what it invalidates. A recorded event order can support a particular explanation while falling short of [deterministic replay](deployment.md#three-reproducibility-claims).
