# From AL to a target package

[Target profiles](target-profiles.md) · [ASIL overview](../../README.md#asil-semantic-interface) · [Dispatch order](dispatch-order.md) · [ABI](calling-conventions.md) · [Deployment](deployment.md)

> A semantic operation may be implemented by instructions, hardware configuration, runtime services, or a verified combination of them.

A package must describe the code **and** the conditions that make it correct. For a native Morton dispatch, changing one descriptor field could suffice. For a software implementation, the same change could require coordinate arithmetic, a guard and a different binary.

## Stage responsibilities

| Producer | What to retain | Example obligation |
| --- | --- | --- |
| AL and the ASC front end | Active definitions, effects, static requirements and permissible alternatives | Resolve every reached `@if_enabled` condition with compile-time evidence |
| ASIL | Common symbol facts, target-dependent differences, dependencies and unresolved checks | Show a caller a changed exported type without loading the schedule |
| AIR-H | Logical domains, algorithm, observable ordering and arithmetic | Preserve a sample operation and its sampler contract |
| AIR-M | Tiles, lane assignment, storage, transfers and synchronization | Choose a permitted mapping and verify coverage |
| AIR-L or a direct backend | Concrete operations, calling convention, guards and configuration requirements | Retain a binding for a hardware operation even when it adds no instructions |
| Linker and packager | Compatible interfaces, final placements, helpers, variants and manifests | Check all linked paths and provide the loader with initialization records |
| Loader, runtime and driver | Actual mappings, permissions, resource generations and launch commitments | Admit work only while the assumptions are valid |

A backend may accept AIR-H or AIR-M directly. It must still discharge or propagate every applicable obligation of the levels it bypasses. Delay specialization only when the earlier representation is well-defined without that decision.

## Queries and implementation choices

`target.supports_uint(64)` asks about type availability. `target.supports_native_mul(u64)` asks about a matching native operation. Proposed `target.mul_implementation(u64)` and `target.div_implementation(u64)` can describe a specific resolved implementation under the effective arithmetic and service contracts.

| Classification | Example for arithmetic on a narrow processor | Required checks |
| --- | --- | --- |
| `native` | One suitable multiply | Width, result, overflow and revision |
| `expanded` | Inline partial products and carries | Every observable result and exception |
| `runtime` | A linked helper | ABI, effects, stack, residency, availability and call policy |
| `unsupported` | No permitted implementation exists | Select another legal candidate or diagnose |

A missing description yields **unknown** to a tool. It is never evidence of `unsupported` or of permission. A required compile-time query must have a definite answer. In a multi-variant build, evaluate [static selection](../language/compile-time-evaluation.md#selection-rules) separately for each resolved context. A runtime choice between validated variants cannot change the types in an already compiled caller.

An 8-bit ALU can implement a 64-bit wrapping add with eight byte operations and carries. Discard the final carry for unsigned wrapping addition. Preserve it for a checked unsigned operation. The target still defines `usize`, pointer representation and valid spans independently. Multiword arithmetic alone provides no indivisible access, lock freedom or interrupt safety. Check [atomic implementation strategies](atomic-lowering.md#implementation-strategies) separately. A required helper conflicts with `@no_runtime_call` unless a different legal implementation is selected.

## One domain, two implementations

Use the [1920 × 1080 example](dispatch-order.md#coverage-and-masks) with 16 × 16 tiles and an X-first Morton assignment. The 120 × 68 workgroup grid has 8,160 valid groups. Both paths must cover each logical pixel exactly once.

| | Native work distribution | Explicit coordinate mapping |
| --- | --- | --- |
| Hardware configuration | Supply group extents, origin, level, axis order and valid-slot policy | Supply a legal linear or compact launch domain |
| Kernel | Read hardware-provided group coordinates | Decode a key or use a verified compact map, then restore the origin |
| Validation | Confirm supported rank, bits, clipping and required physical behavior | Check the padded envelope, invalid slots, overflow and participation |
| Reuse | The same binary can serve linear and Morton descriptors when its inputs and assumptions agree | Changing the decoder normally changes code |

On the native path there need be no interleaving instruction in the shader. Do not decode an already transformed ID twice. On the software path, decoding all keys of a 128 × 128 envelope requires suppressing 8,224 invalid group slots. Both paths still guard the eight invalid rows in the final pixel tiles. A forced mapping, native execution and an actual hardware issue sequence are [different requirements](dispatch-order.md#schedule-requests).

Likewise, an opaque texture can use a target sampling operation, for example an appropriate SPIR-V image operation. A CPU implementation needs the address mapping or an authorized converted representation **and** the sampler behavior. Never infer texture layout from the dispatch order. Preserve the original coordinates of [cropped views](../language/storage-layouts.md#subview-composition).

## ASIL snapshots

Serve a common interface and fetch a profile-specific projection only as needed. This partial response for the matrix example has static tile facts and a pending launch. The identifiers are local to this example.

```json
{
  "symbol": "F1024",
  "revision": 42,
  "contract": "C1024",
  "profile": "gpu.compute@1.0",
  "target": "MyGPU.rev2",
  "schedule": "S16",
  "reads": ["max_x", "max_y", "max_items"],
  "tile_yx": [16, 16],
  "static_shape": "verified",
  "admission": "pending",
  "partial": true
}
```

Possible calls in a client pinned to one snapshot follow.

```text
semantic.get_profile("MyGPU")
semantic.get_requirements("F1024")
semantic.get_schedule("F1024", "MyGPU")
semantic.check_compatibility("F1024", "MyGPU")
semantic.explain_lowering("F1024", "MyGPU")
semantic.get_deployment("image17")
```

A consumer can parse a common record without a device backend. Require the appropriate schema, contracts and implementations to verify or execute a target-specific operation. Omission never implies that a check passed. Share only facts that actually agree across contexts. If `@if_enabled` selects different definitions, report the selected declaration and its actual signature in each context.

## Linking and packaging

For a direct native edge, verify compatible ABI, calling modes, symbol binding, layout, alignment, endianness, address spaces, runtime and reachable effects. Resolve versions and imports. Revalidate after inlining, relaxation, wrapper generation or helper insertion. Two separately compiled entries that agree on `u32` can still disagree on the size of a structure containing `usize`. Reject incompatible edges unless a verified adapter satisfies the complete interface.

For a host-to-device edge, bind a host stub to a device entry and an explicit descriptor schema. Validate argument transport, resource handles, data conversion, ownership, visibility, launch geometry and completion. A host pointer cannot become a device address by sharing a numeric width. Keep transfer obligations and [leases](../language/escape.md#three-ways-to-submit-input) through all consumers.

A package may carry several native variants and portable AIR for a later JIT. Identify the profile, ABI, requirements, schedule, resource bindings and evidence for each. Choose a compatible variant before effects begin. Missing optional variants may be skipped. Fail if a required entry has no legal route. Reapply the same checks after JIT compilation or replacement.

## Dependency-driven reuse

| Change | Recheck | Potentially reusable |
| --- | --- | --- |
| `UInt<24>` becomes available to a reached static test | Active interface, selected arms, callers, ABI and downstream artifacts | Unrelated symbols |
| Entry changes from helper to inline expansion | Code, stack and residency evidence | Unchanged algorithm and call signature |
| Only a native issue descriptor changes | Mapping, masks, admission and dispatch records | Binary independent of that selection |
| A partition loses a core | Affected schedule, reservations and generation-dependent assumptions | Code independent of core count and physical IDs |
| Debug code adds a scratch allocation | Final usage, occupancy, admission, timing and dependent proofs | Unaffected variants |
| Option origin changes with identical resolved facts | Explanations and build record | Computations reading only the value |

Key a result by the facts it used, including relevant negative answers, versions and constraints. If its dependency set is incomplete, revalidate conservatively. Reusing a binary never reuses a live reservation. See [configuration history](configuration.md#configuration-provenance) and [revision-aware analysis](semantic-analysis.md#configuration-and-reuse).
