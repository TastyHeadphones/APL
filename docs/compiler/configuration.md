# Application profiles and configuration provenance

[Target profiles](target-profiles.md) · [Lexical settings](../language/attributes.md#inheritance-and-precedence) · [Build records](deployment.md) · [Astra DBG](astra-dbg.md)

> Configuration may specialize an implementation, but shall never silently weaken the program's semantic guarantees.

## Application-specific profiles

A Target Profile describes an execution environment. An application profile requests settings for a particular workload in that environment. Installation policy, runtime authorization and resource commitments still apply. A program may opt into a diagnostic or request a smaller partition. A configuration file cannot grant access to a device, another application's trace or a privileged operation.

An illustrative TOML fragment selects a graphics workload, its resource preferences and a narrow capture. The numbers are synthetic. They do not define a device limit.

```toml
[match]
application = "demo.renderer"
build = "B17"
api = "vulkan"
profile = "gpu.graphics"

[resources.parameter_buffer]
minimum_bytes = 1048576
preferred_initial_bytes = 16777216
budget_bytes = 16777216
adaptive = true

[capture]
queue = "graphics0"
submission = 29
command_buffer = "cb7"
draw = 1024
pipeline = "opaque"
include = ["air", "isa", "resource_usage"]
```

Bind an application rule to a verified workload identity and applicable version, API, context and device. A display name alone cannot grant authority. A profile can also request compatible API feature choices, driver workarounds, trace categories and shader dumps. Recheck API declarations and effective device support. A setting cannot remove a mandatory erratum workaround. Restrict inspection to authorized code and data.

## Resolution rules

Every configurable field declares its type, units, scope, authorized writers, source precedence, binding stage and dependencies. Keep a configuration schema version. Reject unknown mandatory fields, invalid units, cycles and conflicts. Report ignored optional fields explicitly.

| Kind | Composition | Example |
| --- | --- | --- |
| Semantic requirement | Satisfy all applicable obligations | Keep required rounding and reduction order |
| Permission or eligibility | Intersect the grants at each boundary | Limit work to the assigned partition |
| Prohibition | Combine exclusions | A ban on capture survives a local request |
| Limit | Apply the tightest compatible bound on the same quantity | System ceiling limits a context's budget |
| Preference | Follow declared authorized precedence and validate the result | A workload can prefer a larger initial buffer |
| Debug request | Match scope and time, then check authority and costs | Capture one command from one submission |

For example, a driver may rank an authorized per-application preference above its default and an allowed per-dispatch preference above both. Reject equally ranked conflicting settings unless an explicit tie rule exists. Never use incidental file discovery order. Preserve AL's existing lexical precedence for source fields. A build setting cannot supply an omitted [atomic order](../language/memory-ordering.md#lexical-atomic-contracts). A request for more optimization cannot authorize approximate arithmetic.

## Binding stages

| Earliest affected stage | Example | Consequence of an effective change |
| --- | --- | --- |
| Semantic analysis | Type availability, reached static test, arithmetic default | Recheck dependent declarations, contracts and callers |
| Optimization and scheduling | Tile, cost model or authorized preference | Reconsider applicable candidates and proofs |
| Code generation | ISA, revision, instrumentation or helper strategy | Re-emit affected code and resource estimates |
| Link | ABI, placement policy or startup plan | Recheck linked paths, footprints and image records |
| Load | Actual board map, imports and permissions | Rebind or reject before use |
| Dispatch | Queue, generation, group count and mask | Recheck admission for the final variant |
| Diagnostics and execution | Trace filter, event threshold or changed pool size | Record the effective interval and affected dependents |

A field can affect more than one stage. A late request to instrument a shader may require new code generation and admission. It cannot retroactively change an already submitted variant. Reject a late change when no authorized rebuild or safe transition is available. Use the [dependency model](profile-lowering.md#dependency-driven-reuse) to avoid rebuilding unrelated entries.

## Configuration provenance

> Every effective configuration shall be explainable in terms of its origin, precedence, constraints, and dependencies.

Keep all candidate values, their origins and reasons for acceptance, override or rejection. Follow the path from a project setting through a build generator, generated compiler command, actual ASC invocation, source overrides and link options where relevant. A runtime field might instead come from a driver default, application rule and device policy. Maintain a history with units, workload, field, generation, sequence, binding stage and responsible component.

| State | Parameter buffer example |
| --- | --- |
| Requested | Application asks for an initial 16 MiB. Driver default is 2 MiB. |
| Resolved | The matching rule wins. A device policy limits this context to 12 MiB, so the legal initial preference is 12 MiB. |
| Effective | The allocator obtains 8 MiB at load, with authorized growth up to 12 MiB. The 1 MiB minimum holds. |
| Observed | After growth the current allocation is 10 MiB. Peak live usage observed so far is 9 MiB. |

Here only the preferred initial amount may fall back. A 16 MiB **minimum** would be unsatisfiable under the same policy, even on a device with abundant free memory. On a second device that permits 16 MiB and can commit that amount, the same request can take effect in full. 2 MiB is 2,097,152 bytes. 16 MiB is 16,777,216 bytes. The application request is eight times the default. The default, preferred initial amount, maximum budget, current allocation and measured use have different meanings even when two numbers coincide.

Proposed interfaces for the same decision include

```text
asc --explain-option contract_fma
asc --explain-placement read_sample
asc --report-memory-usage
semantic.get_effective_option("F1024", "contract_fma")
debug.get_effective_option("graphics0", "parameter_buffer")
```

ASC can explain the build-time decision and list pending runtime checks. A live debugger needs the actual resolution and allocation events to report observed use. An absent observation remains unknown.

## Dynamic resource adaptation

A tiled renderer might use a parameter buffer for transformed vertex attributes and geometry or binning records. Estimate its pressure from the actual stored records, per-view duplication, tile references and in-flight workload. Multiple render targets alone do not prescribe a multiplier. Distinguish vertex data from per-pixel attachments. Treat the example as a resource policy, independent of any vendor's driver settings.

A possible adaptive policy collects pressure and overflow events, grows on sustained demand and shrinks only after a longer quiet interval. Use separate thresholds to avoid repeated grow/shrink cycles. Round in checked arithmetic to the device granule. Account for other contexts, live leases and any temporary coexistence of old and new allocations during relocation.

- Preserve the minimum and all hard budgets. Validate progress and any affected assumptions before committing a new allocation.
- Keep in-flight accesses on valid storage until a verified handover. Update dependent descriptors and generations. Log the previous value, new value, trigger and disposition.
- If growth fails, use only an authorized recovery path, such as a semantically equivalent partial render. Report exhaustion if no such path exists. Partial rendering must preserve ordering, attachments and visibility.
- A peak from a capped buffer can understate unconstrained demand. Record overflow, partial renders, sample gaps and attribution separately. Measurements cannot establish a safe hard bound on future use.

For replay, retain decisions and their effective intervals or pin an approved policy and its required input trace. Rebuilding a binary alone cannot recreate an allocator's history.
