# Placement, privilege and resource contracts

[Attributes](attributes.md#applicability-and-diagnostics) · [Target profiles](../compiler/target-profiles.md) · [Linker checks](../compiler/memory-placement.md) · [Launch checks](../compiler/resource-admission.md)

> Resource requirements define the conditions for correctness. Resource preferences guide optimization. Resource budgets constrain implementation choices.

**Design draft.** Check each obligation at the earliest stage with enough information. Carry every remaining obligation to a named later check. A required compile-time value must still be known at its point of application. The attribute names and fields below illustrate the design.

## Code and data placement

Suppose a firmware image must service a device while external code storage is unavailable. The target has instruction and data tightly coupled memory (ITCM and DTCM).

```text
@place(memory.dtcm)
@align(32)
var samples = Array<u32, 256>.repeat(0u32)

@place(memory.itcm)
@resident(memory.itcm)
@data_access(memory.dtcm, memory.sram)
@no_heap
@no_block
@no_runtime_call
fn read_sample(i: u8) -> u32 {
    samples[i]
}

@prefer(memory.fast_code)
fn scale(x: u32) -> u32 {
    x * 2u32
}
```

Assume four-byte `u32` storage. The table needs 1,024 bytes and a suitably aligned base. The index proof covers all 256 values of `u8`. A profile must also provide a legal location for any stack accesses, literals or generated checks. A hidden runtime helper outside ITCM can violate two independent contracts.

| Proposed attribute | Governs | If an implementation cannot satisfy it |
| --- | --- | --- |
| `@place(region)` | The named function's own emitted code or a specified storage object | Reject the placement |
| `@prefer(region)` | A placement preference for code or data | Use a legal alternative and report the reason |
| `@resident(region)` | Every required instruction on the entry's execution paths during its declared use | Verify the final linked closure or reject |
| `@data_access(region, …)` | Allowed data accesses on those paths, including implicit transfers by generated code | Prove containment or diagnose |
| `@no_heap` | No reachable heap allocation on the protected path | Check callees and generated helpers |
| `@no_block` | No operation with a blocking effect on that path | Check waits, locks and runtime services |
| `@no_runtime_call` | No calls to runtime services on that path | Use an eligible inline implementation or diagnose |

Specify the scope of an entry obligation, including which fault or interrupt paths the profile covers. Blocking restrictions alone give no bound on instruction count. Placement does not implicitly set read, write or execute permissions, and a path constraint does not silently relocate unrelated callers. If inlining or code cloning creates another live instance of constrained code, check that instance too.

A placement policy can resolve abstract classes such as `memory.fast_code`, `memory.fast_data` and `memory.local` to target regions. Record the resolved address space, sharing domain and region. A concrete required region cannot be silently replaced. When a file or declaration group supplies a placement **preference**, apply it only to eligible declarations. For example, a proposed `@file(prefer(memory.fast_code))` supplies a default for code. A nearer preference can override it. A declaration's hard requirement remains binding. Apply the ordinary [descriptor rules](attributes.md#named-descriptors).

## Privileged operations

A proposed `@requires_privilege(supervisor)` declares an entry precondition. `@interrupt_handler` also requires a supported interrupt ABI, entry and return protocol, register preservation and an appropriate stack. Check callers and any authorized transition mechanism. Merely attaching an attribute or selecting `cpu.kernel` cannot change the executing privilege.

Proposed queries such as `target.supports_privileged_operation(op)`, `target.supports_mmio()` and `target.supports_virtual_memory()` describe the resolved compilation environment. Verify the actual binding and current authority before use. A supported MMIO instruction still needs the correct device, mapping, permitted transaction and revision. A [local interrupt mask](volatile-and-mmio.md#critical-sections) does not exclude a second core or DMA.

## Resource amounts and progress

```text
@spmd
@requires_resource(memory.local, minimum = 32768usz)
@resource_budget(stack = 4096usz, scratch = 8192usz)
@requires_concurrent_residency(2)
@requires_progress(workgroup)
fn cooperative_step() -> unit {
    exchange_with_peer()
}
```

Assume a two-group collaboration on one scheduling domain. The named peer routine supplies a separately checked communication protocol. For this example, local memory means shared bytes per group, stack means bytes per invocation and scratch means private backing bytes per group in another pool. The two-group residency requirement applies to **those peers**, not any two independent groups. `workgroup` requires progress for each ready participating group under the profile's stated assumptions. Syntax for describing arbitrary peer sets remains open.

Every resource field needs a unit, accounting domain, owner, interval and aggregation rule. Reject ambiguous fields. Attribute fields follow the [attribute rules](attributes.md), without introducing named function arguments. Values are checked constants. A requirement on an actual dynamic size can instead be expressed through a precondition and a checked runtime request.

- A minimum constrains available capacity for the specified use. Actual demand can be larger. Charge at least the maximum of that minimum and the verified demand for the same bytes, with target rounding.
- A budget is a hard upper bound on the stated quantity. A preference can only choose among candidates within it. Distinguish payload, reserved bytes and total charge including padding.
- Count simultaneously live distinct allocations, including hidden state, spills and instrumentation. Identify overlapping claims on a shared resource before adding them. A reusable block may cover disjoint phases only with a proved lifetime boundary.
- Check additions, products and granule rounding without wrap. For stacks include caller frames, ABI costs, live paths, nested handlers and bounded recursion. Unknown depth cannot establish a fixed static budget. Use a permitted checked strategy when the contract allows one, otherwise diagnose.

## When checks run

| Stage | Example | Required action on failure |
| --- | --- | --- |
| Compile | Invalid target kind, conflicting units, known excess, unsupported privilege | Diagnose the declaration or candidate |
| Link | Final helper, stack use or section violates the entry contract | Change to a legal implementation or fail the link |
| Load | Actual map, backing asset or available runtime is incompatible | Decline the image or variant before entry |
| Dispatch | The final kernel cannot get the required peers or resources | Try a permitted equivalent plan or refuse submission |
| Execution | A dynamic budget, lease or backing condition changes | Follow the declared failure or recovery protocol while protecting outstanding uses |

A fallback may change the schedule only within the program's [contract](../compiler/dispatch-order.md#schedule-requests). It cannot discard an explicit requirement. A requirement attached only to a rejected schedule need not constrain an independently valid alternative. Do not replay an operation that may already have produced effects without a separate recovery contract.
