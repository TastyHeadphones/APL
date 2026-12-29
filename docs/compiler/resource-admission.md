# Resource topology, admission and forward progress

[Profile facts](target-profiles.md#which-facts-are-known-when) · [Resource contracts](../language/resource-contracts.md) · [Synchronization](../language/synchronization.md#forward-progress) · [Runnable checks](../../experiments/README.md#dispatch-admission)

> Every operation must respect the capabilities, permissions, ownership, and lifetime of all resources on which it depends.

## Hardware resource topology

Describe packages, devices, cores, clusters, compute units, hardware threads, local memories, queues, copy engines and interconnect paths with stable identities within a generation. Use containment for membership and explicit relations for shared pools, visibility, reset, synchronization and scheduling domains. Siblings may have different capabilities. A physical topology can remain private behind a virtual device's logical resource IDs.

| Exposure | Example | Checks still needed |
| --- | --- | --- |
| Unified | The runtime schedules across eligible cores | Common capabilities or a guarded per-core selection |
| Standalone | Each core is exposed as an independent endpoint | Startup, address views, queues, interrupts, firmware and shared dependencies |
| Partitioned | One context gets a subset of compute units | Effective masks, budgets, lifetime and reassignment |
| Virtual | Guests see assigned logical devices | Address translation, access control, command validation, reset and fault containment, shared memory and service guarantees |

A selection mask specifies eligibility. An affinity preference influences placement. Neither proves isolation. Document shared caches, bandwidth, firmware, faults and quality-of-service limits independently. Provision per-thread stack, TLS and startup state before enabling another hardware thread.

### Hardware resource enable masks

Normalize each set to a shared ID space and generation before intersecting. In the example below, each mask uses the same eight positions, with unit 0 at the right.

```text
physical             11111111
functional           11111101
enabled by system    01111111
assigned partition   00111100
permitted context    00011100
dispatch candidates  00011010
eligible             00011000
```

In this example unit 1 is absent from the functional set and units 3 and 4 survive. An application-specific configuration can narrow the candidate set using a logical mask. The following partial TOML names the same bit positions as the example. For this example the logical map is the identity. A driver translates virtual IDs into the current physical map internally.

```toml
[dispatch]
id_space = "partition_a.logical"
candidate_mask = 0x1a
selection = "allowed_set"
```

An allowed-set request can use the intersection if the contract still holds. A demand for exactly `00011010` fails. A preference can lose preferred units and try others only inside the authorized set. Distinguish an absent optional filter from an explicitly empty set. For nonempty work, no eligible unit means no admission. Apply feature, locality and peer checks to the survivors. Busy units, credits and arbitration determine immediate availability separately.

> The transfer of dispatch ownership shall never implicitly expand resource access authority.

If a local dispatcher hands unissued children to a global scheduler, preserve the originating partition, resource permissions, bounds, synchronization domain, leases and outstanding completion obligations. Intersect with the receiver's permissions and validate the destination mapping. Account for every child exactly once. A payload stored only in a core-local register may require an authorized transfer and a visibility dependency before migration. If these are impossible, keep the work local or use another authorized plan.

## Progress and concurrent residency

Apply the [three levels of progress analysis](../language/synchronization.md#three-levels-for-future-gpu-and-npu-lowering) to the **final variant**. Check the actual queue, domain, masks and participating groups.

| Fact | Question |
| --- | --- |
| Concurrent residency capacity | How many groups could fit under all relevant limits? |
| Concurrent residency guarantee | Will the required peers be resident together for the specified interval? |
| Preemption capability | Which resources can a suspended group release, and when can it resume? |
| Forward progress guarantee | Which ready participants must receive execution opportunities, under what assumptions? |
| Scheduling fairness | Can one eligible participant be indefinitely bypassed? |
| Reservation | Which commitments will the runtime keep through the last dependent use? |

Consider two mutually dependent groups on a single execution unit with 64 KiB of available shared local memory. Each publishes a flag and waits for its peer. Waiting groups retain their allocations. The example assumes no preemption, no other occupants and no tighter limits. Round each charge to the hardware allocation unit first. Here both sizes are exact multiples of that unit.

| Final variant | Bytes per group | Memory upper bound | Two-peer request |
| --- | ---: | ---: | --- |
| Original | 32,768 | 2 | Still needs a scheduling guarantee |
| Instrumented | 33,792 | 1 | Reject this variant before launch |

The upper bound here is `floor(65536 / bytes_per_group)`. Two instrumented groups need 67,584 bytes, **2,048 bytes over capacity**. With only one group resident, its peer could remain queued forever. This is a potential cycle. A rejected launch has never executed and cannot be reported as an observed deadlock.

In a real admission decision include registers, spill storage, slots, actual competing commitments, bank or cluster limits, allowed placement, synchronization and dependencies. Two free slots in separate domains cannot satisfy a same-unit requirement. A preemptive schedule might satisfy progress without simultaneous residency if that is all the contract asks for. It cannot waive an explicit residency requirement. A residency guarantee alone cannot prove a program free from cyclic waits. `spin_hint()` contributes no progress guarantee.

> The ability to execute an operation does not imply the ability to complete it. Execution progress and resource availability must be considered whenever correctness depends on them.

## Query, reserve and commit

> Resource availability is an observation. Resource reservation is a commitment.

1. **Query** a snapshot for planning. Other work can consume capacity before the next instruction.
2. **Reserve** against current availability and policy as one admission decision. Bind a unique, move-only token to the queue, partition, resource set, generation, final requirements, variant and duration. Coordinate all required pools. On failure, roll back provisional claims.
3. **Commit** by validating and consuming that token exactly once with the matching submission. Close the race with reconfiguration and replacement. A failed submission must identify who retains or releases each claim and whether any work could have started.
4. **Release** unused reservations on owner cleanup. Committed claims transfer to the operation. Release each only on verified last use, including cancellation and device failure. Enqueue acknowledgment, loss of a handle and timeout cannot discharge a live [lease](../language/escape.md#staged-completion).

Illustrative AL using the existing [consuming optional match](../language/optional.md#ownership-of-the-payload). The example assumes the commit succeeds for this still-valid token and the completion path accounts for errors.

```text
let reservation = device.try_reserve(requirements)
match (move(reservation)) {
    some(resources) => {
        let task = device.dispatch(kernel, move(resources))
        await task.completed()
    }
    none => {
        use_fallback()
    }
}
```

The fallback must satisfy the program contract. A runtime can implement reserve and commit as one indivisible submission. It need not allocate a public token in that case. A lease on input bytes cannot reserve compute capacity, and a compute token cannot keep a borrowed input alive by itself.

## Reconfiguration

A resource generation identifies a configuration of a specific resource set. Keep it distinct from allocator reuse generations, image revisions and profile versions. A command recorded against an older generation might be submitted much later.

1. Stop new conflicting admissions. Honor existing reservations or invoke their agreed revocation protocol. Coordinate submissions already in progress.
2. Drain, safely migrate or quiesce outstanding users. Check completions, memory visibility, mappings and any required isolation before reassignment. Failed cancellation alone does not establish quiescence.
3. Publish a consistent new generation and resource map. Prevent stale identities from becoming valid again through ID reuse or counter wrap.
4. Reject stale tokens. Revalidate affected queued descriptions, launch assumptions and cache entries. Never attach a fresh generation number to an old proof without checking its dependencies.

A shader independent of the number of cores may keep its [binary](profile-lowering.md#dependency-driven-reuse) after a partition shrinks. The dispatch metadata and old commitments need separate validation. If the shader used the core count as a compile-time divisor, recheck the generated code as well.

**Open work.** Define concrete scheduler guarantees for each backend, cooperative group naming, bounded reservation expiry, cancellation and failure delivery. No general proof of program termination follows from admission.
