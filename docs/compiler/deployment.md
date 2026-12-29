# Deployment manifests and reproducibility

[Target profiles](target-profiles.md) · [Memory plan](memory-placement.md) · [Application policies](configuration.md) · [Capture and replay evidence](astra-dbg.md)

**Design draft.** An embedded application can finish booting from a memory card and still need that card for the next scene. The loader must know which dependencies survive startup. The compiler can describe those obligations. Only the platform can establish the live mappings and enforce their duration.

## Three records

| Record | Producer and consumer | Contents |
| --- | --- | --- |
| Build Manifest | ASC, linker and build tools → rebuild or audit | Exact inputs, versions, resolved choices, target assumptions and output identities |
| Deployment Manifest | Packager → loader, runtime and driver | Required entries, resources, startup actions, permissions, dependencies and remaining checks |
| Runtime capture | Loader, runtime, driver and debugger → investigation or replay | What was bound, admitted, observed or changed, with evidence and gaps |

Keep a human-readable deployment report alongside the machine-readable contract. Use stable IDs to join records, including the exact image and variant. A report is not itself evidence that loading or execution succeeded.

## Build manifest

For a reproducible build, retain the source revision and complete input identities, including generated files, imports, dependency versions and build scripts. Record the compiler, linker, backend, libraries, configuration schema, target description and errata, resolved profile and extensions, ABI, source defaults, evaluation and proof settings, selected schedules and output layout. Include text data versions, tuning inputs, candidate set, seeds and the selected result where they influence output.

Define the reproducibility boundary, for example a linked image and its deterministic metadata. Normalize paths, timestamps and ordering within that boundary. Freeze measured tuning choices or record enough deterministic inputs to recreate them. Keep machine-specific provenance and measurements in linked side records when their bytes may legitimately vary. Repeat the build in a clean environment and compare the declared outputs. A recorded command line alone cannot establish reproducibility.

## Deployment manifest

The following abbreviated JSON projects part of the [board example](memory-placement.md#load-address-and-execution-address). `load` and `run` are CPU byte addresses. Region and policy references resolve in the identified platform description. This fragment illustrates data relationships, not a complete loader input or a finalized wire format.

```json
{
  "schema": 1,
  "build": "B17",
  "image": "image17",
  "profile": "cpu.freestanding@1.0",
  "target": "boardA.rev2",
  "layout": "boardA.map3",
  "startup_owner": "platform_loader",
  "sections": [
    {"id": "boot", "action": "direct", "load": 134217728, "run": 134217728, "bytes": 4096},
    {"id": "handler", "action": "copy", "load": 134221824, "run": 0, "bytes": 3072, "region": "itcm"},
    {"id": "coefficients", "action": "copy", "load": 134224896, "run": 536870912, "bytes": 512},
    {"id": "samples", "action": "zero", "run": 536871424, "bytes": 1024},
    {"id": "stacks", "action": "reserve", "run": 536872960, "bytes": 4096}
  ],
  "entries": [
    {"id": "sample_irq", "requires": ["handler", "coefficients", "samples", "stacks"],
     "activation": "after_visibility_and_protection"}
  ]
}
```

A full manifest binds image components, integrity identities, entry points and imports, target versions, relocation records, initializers, alignments, region and agent permissions by phase, required hardware resources, startup dependencies, backing assets and release conditions. Include any mandatory loader capabilities, fallback variants and outstanding verification requirements. Validate lengths, units, addresses, references, feature versions and action dependencies before relying on the records. Reject an unknown mandatory action.

## Who does the work

1. **ASC and linker** resolve symbols, verify final placement and reachable code, and report remaining runtime predicates. Emit the initialization plan and [memory report](memory-placement.md#deployment-report).
2. **Packager** binds a plan to each actual image or variant. Select one owner for startup and describe its prerequisites.
3. **Platform loader or generated startup** checks the live platform, reserves ranges, copies or maps, initializes and relocates, publishes code and sets protection. Verify all prerequisites before enabling each dependent entry. On failure keep that entry disabled and unwind only resources safe to reclaim.
4. **Runtime and device driver** validate each binding, admission and generation. Retain resources through verified completion. Revalidate affected assumptions after reconfiguration.
5. **Astra DBG** joins the selected build, deployment and execution records. Report a missing event as unknown. Never treat a proposed configuration as an observed one.

A platform can supply its own loader and protection transition protocol. A statically linked image may complete most checks at link time. Any remaining environmental assumptions must be explicit.

## Resource residency and removable storage

Specify **what** must remain available, **where**, **when**, **to whom**, and **how it may be released**. Use a backing store, host memory, device memory or local memory as distinct domains. A mapped file may still depend on its backing medium.

| Lifetime | Example | Possible release evidence |
| --- | --- | --- |
| Application | Main image and essential tables | Shutdown after dependent work ends |
| Module | Dynamically loaded code | No remaining call path, callback or pending operation |
| Scene | Models and textures | All scene consumers and streaming jobs finished |
| Frame | Transient render data | Last dependent fence, including overlapping frames |
| Dispatch | Kernel scratch and bindings | Verified completion for that dispatch |
| Explicit lease | A DMA source shared across tasks | Last relevant access under the lease contract |

Classify dependencies individually. `fully_resident` means the required contents are established in the specified domain throughout the promised interval. `requires_backing_storage` retains a dependency for future reads, reloads, streaming or writeback. A resource can be fully resident for one frame and still need backing storage later.

Consider an application loaded from a removable TF card. The code, current texture and first model are in memory. A second model streams on demand. The code can run after startup, yet the next scene still depends on the card. To release the medium, stage all remaining required data or establish an authorized alternate source, finish or safely cancel dependent I/O, release mappings and account for pending writes. Check every outstanding consumer. The manifest can report dependency release for this application. Platform-wide safe removal still belongs to the OS or device manager.

Unexpected removal needs a defined response. A missing optional asset may use an approved substitute. A missing required dependency must stop the affected operation safely. A stale mapping cannot count as a valid copy.

## Three reproducibility claims

| Claim | Required comparison | A reason it could fail independently |
| --- | --- | --- |
| Reproducible build | Declared artifacts from the same recorded inputs | Tuning rerun selects a different schedule |
| Reproducible deployment | Equivalent validated mappings, grants, bindings and resource guarantees | Different effective permission granule or partition |
| Reproducible execution | Specified observations under a stated replay model | Atomic order, DMA arrival, interrupts or external input changed |

Choose the replay goal explicitly. Output agreement under an arithmetic contract, matching selected resource events and deterministic replay of a recorded execution require increasing amounts of evidence. Matching final values alone cannot prove identical interleaving. Include relevant inputs and external state, synchronization and atomic observations, queue dependencies, effective settings, resource adaptations, debug interventions and scheduler choices. A timestamp ordering across unsynchronized devices cannot supply a missing causal order.

Report which events are available and which decisions remain uncontrolled. Refuse an exact replay claim when a required choice is missing. A partial trace can still explain an admission failure without being sufficient to reproduce the run.
