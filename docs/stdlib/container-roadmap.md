# Container extensions and unresolved decisions

[Library layers](README.md#three-layers) · [Current growth contract](dynamic-arrays.md#growth-limits) · [Views](../language/slices.md) · [Iteration](iterators.md)

**Discussion record.** The following sketches identify questions for the container, error-handling and heterogeneous programming designs. The examples describe possible interfaces. Programs cannot yet depend on the names, failure types or stronger guarantees below.

## Growth and failure

The current contract requires valid ownership, cleanup and initialized storage on every exit. Consider a **strong failure guarantee** for `try_reserve(n)` and `try_reserve_additional(n)`. Failure would preserve the original count, capacity, values, order, allocation and live resource owners. Distinguish an unrepresentable request from an allocator refusal and an element transfer failure.

| Candidate strategy | What must be established before changing the source |
| --- | --- |
| Transfer a trivially relocatable representation | Once transfer starts, all remaining steps through publication can complete |
| Move each element with a `NothrowMovable` guarantee | Allocate and finish other fallible preparation first |
| Prepare a second copy | Require an authorized duplication operation, destroy the constructed prefix exactly once on failure and leave the source intact |
| Move with possible failure | Require reliable rollback, restrict the operation or explicitly choose a weaker contract |

An implementation cannot infer the strong guarantee from `Movable` alone. A hidden expensive clone also needs a policy decision. Decide how to express the capability, how to report progress and errors, and when `Result<T, E>` or exceptions are appropriate. Check allocator propagation on clone, cross-instance replacement and swap, pool reset, maximum capacity queries, default allocator selection and optional growth policies together. Keep the existing [reclamation rule](allocators.md#allocator-type-and-instance) in every case.

## Controlled append

```text
let (existing, writer) = data.split_for_append()
```

A possible API for command recording and streaming would lend a shared prefix `[0, count)` and exclusive initialization access to `[count, capacity)`. No relocation, reordering or growth is available to the writer. It can expose spare slots as `Uninit<T>`. Publish only a fully initialized prefix of those slots. Existing views retain their original bounds.

Specify whether commit consumes the writer, when the new count becomes observable and who cleans up unpublished values on cancellation or unwind. Track device leases on both regions and any shared maintenance granules. Until such a protocol exists, the ordinary [structural mutation rule](dynamic-arrays.md#structural-mutation) still applies.

## Fixed capacity with a runtime count

`StaticVector<T, Capacity>` could provide an inline `Array<Uninit<T>, Capacity>` with a runtime `usize` count. Only the initialized prefix participates in reads, moves and destruction. No append can trigger a heap reallocation. At capacity zero it would be both empty and full. A known impossible required push could be diagnosed, `pop()` would return `none` and a fallible `try_push` should give the caller back an unconsumed owner on failure.

A mesh shader might gather a variable number of survivors into `StaticVector<MeshVertex, 256>` and `StaticVector<MeshPrimitive, 128>`. The numbers are example bounds. ASC could choose registers, local or shared storage, or a target vertex buffer when their contracts permit it. A static limit alone grants no concurrent append capability. Decide the failure type, initialization protocol, address stability, overflow handling and parallel compaction contract before promising these APIs.

## View extensions

- Explore `StaticSlice<T, N>` and `MutStaticSlice<T, N>` for a verified count independent of fixed-array object storage. A zero-length static view could carry shape alone. Keep [whole-object borrowing](../language/slices.md#zero-extent-follows-the-storage-rule) subject to the full storage check.
- Compare specialized `AtomicSlice` and `VolatileSlice` types with access parameters. Preserve ordering, scopes, granularity, visibility and observable access counts wherever required.
- Specify constructors, layout parameters, step units, negative or zero steps, overlap proofs and mapping queries for [strided and tensor views](../language/storage-layouts.md). Clarify when a mapped resource permits an ordinary contiguous borrow.
- Decide how the generic iterator protocol expresses source loans, per-step lending lifetimes, copied state, sentinels, `is_end()` and early cleanup. Compare reversed traversal, overlapping windows, streams and generators. An end cursor still depends on its traversal domain.

These questions can be tested independently. A change to one interface must preserve the allocation, access and traversal obligations of its input.
