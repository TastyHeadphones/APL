# Allocation policy and resource identity

[Standard library](README.md#three-layers) · [Dynamic arrays](dynamic-arrays.md) · [Memory domains](../language/memory-domains.md#target-and-resource-descriptions) · [Open questions](container-roadmap.md)

> Allocation policy belongs to resource management. Algorithms should depend only on the access guarantees they actually require.

## An intrinsic library type

`DynamicArray<T, A>` is a resource owner in the intrinsic standard library. The allocator parameter A participates in its type identity. `DynamicArray<T>` abbreviates `DynamicArray<T, DefaultAllocator>`. Resolve the default under an explicit [target profile](../compiler/target-profiles.md). Include the selected allocator type in affected interfaces. A [resource budget](../language/resource-contracts.md#resource-amounts-and-progress) can also constrain which allocations are legal at a particular entry. Require a usable allocator or diagnose the construction when the environment has no such default. A freestanding target need not supply a general heap.

```text
var a = DynamicArray<i32>()
var b = DynamicArray<i32, HeapAllocator>()
var c = DynamicArray<Vertex, ArenaAllocator>(ref arena)
var d = DynamicArray<u64, GpuLocalAllocator>()
var e = DynamicArray<f32, HostVisibleAllocator>()
```

These allocator names and constructors illustrate policies. The precise default generic parameter grammar, allocator operations, instance capture and allocator lifetime syntax remain under design. A borrowed instance must outlive every dependent allocation. A shared reference only permits allocation if the instance's contract supports it.

Keep an inspectable AL implementation and ASIL contract. ASC may recognize a resolved allocation, growth or reclamation operation and lower it to a target primitive. User implementations can supply the same contracts subject to verification. A method name alone is insufficient evidence.

## Allocator type and instance

> Every allocation shall retain sufficient information to permit its correct deallocation or reclamation throughout its lifetime.

| Fact | Example | Why it matters |
| --- | --- | --- |
| Allocator type | `ArenaAllocator` | Determines policy and operations in the owning type |
| Instance | Arena A or Arena B | Determines who can reclaim this allocation |
| Allocation identity | The seventh live request in A | Distinguishes reuse and the allocation's lifetime |
| Storage identity and interval | A suballocation at byte 4096 | Relates aliases, views and bounds |
| Address space and mapping | Device global, mapped on GPU 0 | Constrains which routes can access storage |
| Memory domain and coherency | Noncoherent host mapping | Determines synchronization and maintenance |

Two arrays can have identical types while drawing from different arenas. Suppose `a` draws from A and `b` from B. For `b = move(a)`, release b's old allocation through its own valid reclamation path. A direct transfer of a's storage must also transfer the matching instance or equivalent reclamation capability. The resulting owner must keep A available for the required lifetime. Reject a transfer that cannot satisfy those obligations. The same issue arises for swaps, pooling and moves across queues.

An arena may reclaim many allocations together. Resetting it has to respect every affected owner, loan and [device lease](../language/escape.md#verified-summaries). A release token can be implicit in a proven region lifetime. No per-element allocator field or uniform pointer ABI follows.

## Views at algorithm boundaries

```text
fn sum(data: Slice<f32>) -> f32 {
    var total = 0.0f32
    foreach copy x in data {
        total = total + x
    }
    total
}

let x = sum(heap_values.as_slice())
let y = sum(arena_values.as_slice())
```

Both owners can supply the same [slice type](../language/slices.md) when their elements and access contracts fit. The algorithm needs no allocator name. It still needs readable initialized values in an accessible space with a live mapping. Taking a slice of a device-only allocation cannot make it host-readable. Retain the resource identity, bounds, permissions and lease facts when specializing this call.

## Allocation and growth

An allocator supplies storage under a size, alignment, address-space and lifetime contract. A container chooses a growth policy and accounts for initialized elements. In-place growth, allocating a replacement and reclaiming an arena are distinct operations. A mapping, external registration or outstanding lease can prohibit relocation even if the element representation is safe to move in bulk. See [relocation](dynamic-arrays.md#relocation) and the [failure design](container-roadmap.md#growth-and-failure).
