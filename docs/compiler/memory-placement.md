# Memory layout, placement and execution paths

[AL contracts](../language/resource-contracts.md) · [Alignment](../language/alignment.md) · [Deployment manifest](deployment.md#deployment-manifest) · [Implementation cases](../reference_manual/target-profiles.md)

> The correctness of a program extends beyond its instructions to the placement, initialization, and availability of every resource required for its execution.

## Three inputs to the loader

| Record | Purpose | Typical producer |
| --- | --- | --- |
| Memory Layout Description | Identify physical regions, address views, capacities, access paths and enforcement limits | Platform or board description |
| Placement Policy | Map abstract classes, mandatory placements and preferences to candidate regions | Application, platform and linker policy |
| Deployment Plan | Bind final sections to load sources, destinations, dependencies, permissions and initialization actions | Linker and packager, validated by the loader |

A region needs an identity independent of its address, address space, origin, length, minimum alignment, supported access widths, cache and maintenance rules, effective permission granules, alias mappings and eligible agents. Include any bank, MPU entry count, power-of-two sizing, subregion or priority limits. Check the actual target. A device with fixed permissions can support static placement without supporting dynamic transitions.

Example board description, using byte addresses and byte counts in one CPU address space.

```toml
[regions.flash]
origin = 0x08000000
bytes = 262144
run = "rx"

[regions.itcm]
origin = 0x00000000
bytes = 16384
load = "rw"
run = "rx"
protection_granule = 4096

[regions.dtcm]
origin = 0x20000000
bytes = 8192
load = "rw"
run = "rw"
protection_granule = 4096

[regions.sram]
origin = 0x20010000
bytes = 32768
load = "rw"
run = "rw"

[classes]
fast_code = ["itcm", "flash"]
fast_data = ["dtcm"]
```

This is a partial example. A complete description must also specify enforcement and agent rights. An executable region at address zero in this board's map does not define AL pointer nullability.

## Load address and execution address

A section can have a persistent load image at one address and execute from another. For data, the second address denotes its runtime storage. A file offset or a removable medium can replace a memory-mapped load address.

| Section | Load source | Runtime base | Bytes | Startup action |
| --- | --- | --- | ---: | --- |
| Boot | Flash `0x08000000` | `0x08000000` | 4,096 | Execute in place |
| Handler code | Flash `0x08001000` | ITCM `0x00000000` | 3,072 | Copy before enabling entry |
| Coefficients | Flash `0x08001C00` | DTCM `0x20000000` | 512 | Copy initialized data |
| Samples | No image bytes | DTCM `0x20000200` | 1,024 | Zero, valid for these `u32` values |
| Worker stacks | No image bytes | DTCM `0x20000800` | 4,096 | Reserve two 2,048-byte stacks |

Reserve the loader's own stack separately. Use checked half-open intervals in the appropriate address view. Check both source and destination footprints, alignment, relocation ranges, collisions, padding and physical aliases. Copy only from available sources. Provide a safe order or staging for overlapping copies. Reservation does not initialize AL objects. Zero-fill is legal only for the required representation and initialization semantics.

A runtime may execute generated startup tables, or a board-specific loader may consume the same plan. Declare who performs each action exactly once. Boot code, its stack and initial tables must be usable before the first action. Diagnose a startup cycle such as a copy routine located only in the ITCM image it must copy. Keep interrupts that depend on a section disabled until it is ready.

## Phase-dependent permissions

Track read, write and execute independently for each phase, mapping and requesting agent. This example uses a policy that excludes simultaneous writable and executable access to the same physical bytes, including aliases.

| Phase | CPU access to handler | Copy engine | Condition to advance |
| --- | --- | --- | --- |
| Load and relocate | Read and write, no execution | Only the authorized transfer, if used | All transfers and fixups complete |
| Publish | Read only, no execution | Writes revoked and drained | Required visibility, instruction synchronization and protection changes complete |
| Execute | Read and execute, or execute only where supported | No writes | All dependent entries and device accesses end before reuse |
| Retire | Revoke entry and mappings as required | No new work | Quiescence and reclamation obligations discharged |

The transition protocol is target-specific. Account for outstanding DMA, writable aliases, cached translations and instruction visibility before granting execution. A CPU mapping change alone cannot establish that a different bus master lost write access. Record what the loader, MMU, MPU, interconnect firewall, runtime or static proof actually enforces. If the contract requires hardware isolation, a compiler check cannot substitute for it.

Execute-only memory (XOM) requires a usable instruction fetch path without ordinary data reads through that mapping. Check literal pools, jump tables and debugger reads independently. Move required data to an authorized readable region or reject the plan. An entry that explicitly needs readable code cannot use an execute-only mapping.

## Protection granularity

> Disjoint storage does not necessarily imply independently configurable protection.

With one permission set per 4,096-byte page, 3,072 bytes of RX code at offset zero and 1,024 bytes of RW data at offset 3,072 do not overlap. They still require incompatible page permissions. Place the data elsewhere, account for a 1,024-byte hole, use a proven finer mechanism or diagnose. A permissive union would violate both requirements.

For an aligned granule model of size G with relative offsets, a nonempty interval `[L, U)` touches granules `floor(L / G)` through `floor((U - 1) / G)`. Handle empty ranges first. Apply the real alignment origin and mapping limits. Recheck after final linking or rebasing. Keep protection separate from object alignment, atomic arbitration, mapping and [cache maintenance](../language/memory-domains.md#maintenance-granularity).

## Execution path residency

For an entry `e` and a phase `p`, let `Reach(e,p)` be the least set containing its possible entry instructions and closed under all feasible control transfers covered by its contract. Let `AllowedExec(e,p)` denote the permitted resident executable bytes throughout that phase. Require

```text
union(FetchBytes(i) for i in Reach(e,p)) ⊆ AllowedExec(e,p)
```

Independently check every data effect against the allowed regions, access mode, lifetime and permissions of the issuing agent. An address range alone proves neither current availability nor authorized access.

1. Start with the entry's own placement. Follow direct calls, indirect targets, tail calls, returns within the protected path, out-of-line blocks, fault handling, cleanup and applicable interrupt paths.
2. Include helpers introduced by lowering, bounds checks, instrumentation, stubs, veneers and long-branch thunks. A jump table is data. Every possible destination is code.
3. Require a verified closed target set or an adequate interface contract for an indirect call. If neither establishes residency, diagnose the unresolved edge. Include a witness path such as `handler → checked_divide → helper in flash`.
4. Check the final linked layout after relaxation. Repeat affected checks after relocation, late binding, JIT compilation or replacement. Retain residency for the entire protected interval.

A function can fit entirely in ITCM and still fail this check. Even complete residency supplies no worst-case execution time bound.

## Deployment report

Report requested and actual placement per symbol, accepted alternatives and fallback reasons, source and runtime addresses, bytes copied, zeroed, reserved and lost to padding, permissions by phase and agent, and failed paths. Include stacks and thread-local storage per enabled hardware thread, nested interrupt costs and any shared reservations. Distinguish physical bytes from mapped aliases. In this example, DTCM holds 1,536 data bytes and 4,096 stack bytes. The 512-byte gap and 2,048-byte tail are separate ranges. They cannot host a single contiguous 2,560-byte allocation.
