# Verify a target variant from source to entry

[Manual](README.md) · [Firmware example](../programming_guide/target-profiles.md) · [Profile model](../compiler/target-profiles.md) · [Manifest](../compiler/deployment.md#deployment-manifest)

## Preserve the evidence at each boundary

For each entry, bind an AL revision, resolved profile and content identity, target description, ABI, reachable definitions, deployment constraints and allowed alternatives. Track each requirement by its origin, subject, scope, units, dependency set, current evidence and the stage that must discharge it.

| At this boundary | Check | Retain for the next stage |
| --- | --- | --- |
| Analyze | Resolve versions, active declarations, type and layout queries | Common ASIL facts and target-dependent differences |
| Lower | Verify the selected implementation and its generated effects | AIR contracts, code, configuration fields and helper edges |
| Link | Compare native interfaces or verify an adapter, resolve placements | Final call paths, section map, resource usage and outstanding guards |
| Load | Verify startup order, addresses, mappings and permissions | Actual bindings, residency interval and release dependencies |
| Submit | Validate the final variant against current policy and resources | A decision and any live commitments tied to the generation |

A proof may discharge a specific check. A guard must dominate every covered use and its facts must remain valid through that use. A missing required static proof cannot be converted into a runtime guard. Carry an unresolved dynamic requirement only to a stage capable of enforcing it before effects begin.

## Work through the firmware example

For `scaled_sample` the input range discharges an array bounds check. It proves nothing about executing a multiply helper from flash. After final instruction selection, resolve the reachable instruction graph, including linker thunks. A reachable external helper fails `@no_runtime_call` and can independently fail `@resident(memory.itcm)`. For indirect calls report the first edge whose target set lacks a suitable contract.

Use a worklist over unique linked targets. A cycle can reach a fixed point for code coverage while stack depth remains unknown. Bound the latter separately. Check data paths, relocation results, startup and [permission granules](../compiler/memory-placement.md#protection-granularity) before accepting the image. Retain a path to each violation for diagnostics.

## Regression cases

| Input or change | Expected decision |
| --- | --- |
| Base profile with a cyclic extension dependency | Reject with the cycle and field origins |
| Unsupported required extension in an otherwise readable ASIL snapshot | Permit partial inspection, refuse affected verification or execution |
| Same CPU ISA, hosted helper absent on the firmware target | Use a legal expansion or fail that variant |
| Same named profile, conflicting public field offsets | Reject the direct link |
| Change only native Morton issue on an independent shader | Revalidate the descriptor and coverage. Reuse code only when independent. |
| Resident helper ends exactly at the exclusive upper bound, then grows one byte | Accept the first footprint, reject the second |
| XOM region contains a required ordinary literal load | Resolve a readable data path or reject |
| Code is resident but the next scene streams from removable storage | Retain the backing dependency |
| Application asks for more than a policy ceiling | Resolve a lower preference with a reason. Reject an unsatisfiable minimum. |

The [placement experiment](../../experiments/README.md#deployment-checks) tests normalized byte intervals, a supplied call graph and a common mask domain. ABI, target discovery, actual loader execution and verification of the supplied graph require separate tests.
