# Astra Target Profiles

[Design index](../../README.md#language-design-notes) · [Programmer walkthrough](../programming_guide/target-profiles.md) · [Compiler walkthrough](../reference_manual/target-profiles.md) · [Application settings](configuration.md)

**Design draft.** An Astra Target Profile is a versioned execution contract shared by AL, ASC, the linker, the loader and the runtime. It specifies the environment a program may assume and the obligations an implementation must meet. Names, examples, encodings and commands in these chapters are proposals. The repository has no shipping backends.

Consider two programs built for the same CPU. A hosted tool may allocate a growable buffer and call a runtime division helper. A boot routine may run before the heap exists and be required to stay in on-chip instruction memory. The same ISA can implement both. Selecting a legal implementation requires knowing which promises hold at each entry.

> Portability comes from preserving semantics across execution environments. Specialization comes from understanding their differences.

## Independent dimensions

Use a named preset as a starting point. Record each dimension explicitly in the resolved result.

| Dimension | Examples of facts to resolve |
| --- | --- |
| Target family and platform | CPU, GPU, NPU, DSP or reconfigurable fabric, target triple where applicable, ISA extensions and revisions |
| Environment | Hosted process, kernel, freestanding firmware, graphics stage, compute queue, graph executor or sandbox |
| Programming model | Sequential functions, SPMD invocations, tensor operations, graphs and dataflow |
| Execution model | Scalar, SIMD, SIMT, VLIW, systolic array, supported mappings and widths |
| Privilege model | Entry level, permitted operations, authorized transitions, interrupt and MMIO rules |
| Memory model | Address spaces, mappings, aliases, coherence, ordering, scopes, atomics and maintenance |
| Types, data layout and ABI | Scalar formats, size and pointer widths, alignment, byte order, entry, binding and calling conventions |
| Runtime services | Startup, allocation, helpers, exceptions, waiting, task submission and completion |
| Capabilities and limits | Required and optional operations, resource units, dispatch geometry, scheduling and progress guarantees |

[SPMD](../language/spmd.md) describes a logical program. One implementation can map it to scalar CPU tasks, another to CPU SIMD lanes and a third to GPU SIMT workgroups. Separately record the mapping of an invocation to a lane, subgroup, hardware thread, execution slot or tile when it matters. Do not infer independent progress, a per-lane program counter or a fixed subgroup width from the programming model.

Optimization modes such as Fast and Extreme, [proof budgets](memory-verification.md#verification-budgets), numerical contracts and diagnostic verbosity answer different questions. A change to any one of them cannot authorize an operation excluded by the others.

## Candidate catalog

| Profile | Typical entry | What needs particular attention |
| --- | --- | --- |
| `cpu.hosted` | Application or shared library | OS ABI, runtime services, threads and dynamic linking |
| `cpu.kernel` | Kernel entry, driver or interrupt handler | Privilege, interrupt context, blocking, stack and device mappings |
| `cpu.freestanding` | Reset handler, firmware or small MCU | Startup ownership, memory map, supplied helpers, no assumed heap or OS |
| `gpu.graphics` | Shader stage | Stage interfaces, resource bindings, derivatives, texture operations and stage limits |
| `gpu.compute` | SPMD kernel | Workgroup shape, local storage, barriers, dispatch order and progress |
| `npu.graph` | Tensor graph | Supported operators, shapes, quantization, transfers and legal graph partitions |
| `npu.kernel` | Programmable accelerator kernel | Tiling, local buffers, matrix instructions and queue dependencies |
| `dsp.compute` | Signal processing routine | Arithmetic modes, circular buffers, scratch memory and DMA overlap |
| `fpga.compute` | Configured pipeline | Configuration identity, streams, resource limits and interface timing contracts |
| `portable.sandbox` | Validated portable AIR module, including a browser host | Checked memory, declared imports, host grants and resource ceilings |

Start implementation experiments with `cpu.hosted`, `cpu.freestanding` and `gpu.compute`. The catalog reserves design space. It implies no universal operation set or backend availability. A package may contain several separately resolved entries, such as a hosted CPU launcher and a GPU kernel.

For `portable.sandbox`, validate types, memory, control flow, budgets and imported services before execution. Host interfaces mediate file, network, graphics and accelerator access. The baseline excludes arbitrary native FFI, physical addresses, MMIO and inline machine code. A denied accelerator import requires an authorized fallback or a failure. Revalidate the selected implementation and imports after substitution. A JIT has the same obligations as an ahead-of-time compiler.

## Which facts are known when

| Record | Question | Example |
| --- | --- | --- |
| Target Profile | What can this compilation assume or require? | Workgroup barriers are available |
| Target Description | What does this hardware and revision implement? | Native two-dimensional Morton issue, limits and mandatory errata |
| Program Requirements | What must hold for this entry and its chosen schedule? | Two cooperating groups must be resident together |
| Runtime capabilities and policy | What does this installation currently provide and permit? | This queue supports cooperative scheduling |
| Resource Description | What actually backs this object? | Mapping, alignment, ownership, permissions and generation |
| Dispatch Configuration | What work is being submitted? | Grid, group shape, arguments, resource set and variant |
| Dispatch Guarantee | What is assured for this launch and duration? | The driver has committed an eligible two-group reservation |

A profile can require a feature whose availability a loader must check. Carry that condition to the check. A live query alone cannot justify an unguarded build assumption. A device may support an instruction, the environment may forbid its use, and a permitted operation may still fail on a particular mapping. Keep the three answers visible.

## Composition and versioning

Resolve one base per entry with zero or more capability sets and namespaced extensions. The following abbreviated TOML describes a hypothetical configuration.

```toml
[profile]
base = "gpu.compute"
version = "1.0"
capabilities = ["spmd@1", "workgroup_barrier@1"]
extensions = ["example.morton_issue@2"]
target = "MyGPU.rev2"
abi = "example.device@1"
```

1. Resolve versions and transitive dependencies. Pin the selected versions and content identities. Diagnose a missing requirement, dependency cycle, incompatible version constraints or conflicting definitions with their dependency paths.
2. Resolve dimensions by their declared composition rules. Require agreement on single-valued ABI facts. Conjoin obligations, intersect permissions, accumulate prohibitions and validate limits in common units. Do not let file order decide a conflict.
3. Validate the result against the target and applicable policy. Preserve unresolved environmental checks with a responsible stage. Allow an optional alternative only when explicitly permitted. An unknown required extension blocks use of the affected entry.
4. Give the canonical resolved content a reproducible identity. Include referenced semantics, versions and ABI dependencies. Preserve the provenance of each field separately. Reordering independent capability declarations need not change the result.

Keep the descriptor schema version, profile version, extension versions, target revision, native ABI version and AIR encoding version distinct. A reader can inspect the common part of a newer record while leaving unknown fields unresolved. Neither a shared profile name nor equal version numbers prove compatibility at a [link boundary](profile-lowering.md#linking-and-packaging).

An [application profile](configuration.md#application-specific-profiles) supplies authorized settings for a workload. It cannot change the meaning of an imported module or confer a privilege. A changed resource partition creates a new [resource generation](resource-admission.md#reconfiguration), even if the profile content is identical.

## How the records fit together

```mermaid
flowchart TD
    A["AL and program requirements"] --> C["ASC and ASIL snapshot"]
    B["Resolved profile and target description"] --> C
    C --> D["AIR and target variants"]
    D --> E["Linker and deployment manifest"]
    F["Board memory layout"] --> E
    E --> G["Loader and live bindings"]
    G --> H["Runtime and driver admission"]
    I["Application settings and policy"] --> H
    J["Resource generation and commitments"] --> H
    H --> K["Decision and runtime events"]
    C --> L["Astra DBG"]
    K --> L
```

A setting bound at compilation also enters the ASC snapshot. The [binding stage](configuration.md#binding-stages) determines which earlier checks a later change must revisit.

## What to read next

| Decision | Design chapter |
| --- | --- |
| Select arithmetic, dispatch, linking or an ASIL query | [From AL to a target package](profile-lowering.md) |
| Express placement, privilege and execution needs | [AL resource contracts](../language/resource-contracts.md) |
| Link a boot image and set permissions | [Memory layout and placement](memory-placement.md) |
| Configure a workload and explain an override | [Configuration and provenance](configuration.md) |
| Load a package, retain assets and reproduce a run | [Deployment and reproducibility](deployment.md) |
| Assign a partition and reserve progress | [Resource admission](resource-admission.md) |
| Explain a failure or an intervention | [Astra DBG](astra-dbg.md) |
