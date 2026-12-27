# Dynamic arrays and structural mutation

[Standard library](README.md#three-layers) · [Allocator identity](allocators.md) · [Slices](../language/slices.md) · [Iteration](iterators.md) · [Future work](container-roadmap.md)

## Ownership and extent

> Capacity describes reserved storage. Count describes initialized elements.

`DynamicArray<T, A>` owns storage obtained through A. Its logical state consists of the storage with its reclamation capability, `count: usize` and `capacity: usize`. Require an eligible T with positive stride and `0 <= count <= capacity`. Preserve the [three distinct regions](../language/ownership.md#allocation-access-and-initialization) of allocation, initialization and authorized access.

| Owner | Length | Storage | Whole-value rule |
| --- | --- | --- | --- |
| `Array<T, N>` | Static N | [Inline fixed layout](../language/alignment.md#fixed-array-layout) | Copyability follows T, including N = 0 |
| `DynamicArray<T, A>` | Runtime | Growable through A | Move-only at all lengths |
| `Buffer<T>` | Resource-specific | Owned allocation | Follow its resource contract |
| `Slice<T>` or `MutSlice<T>` | Fixed for the loan | Borrowed from an owner | Copy shared views or transfer exclusive ones |

An empty dynamic array has count zero. Reserved capacity may be positive. Only `[0, count)` contains live T values. Ordinary element pointers, slices, traversal and destruction cover this prefix. Spare space `[count, capacity)` grants no T reads. Initialize each slot before publishing it. A zero-length fixed array remains a fixed value.

```text
var values = DynamicArray<i32>()
values.reserve(8usz)
values.push(10i32)
values.push(20i32)
values.push(30i32)

let n = values.count()                # 3usz
let cap = values.capacity()           # At least 8usz
let bounds = values.as_ptr().elembnd() # (0sz, 3sz)
let snapshot = values.clone()
let target = move(values)
```

An implicit copy such as `let other = target` is invalid even for a copyable element and an empty collection. Explicit `clone()` creates an independent container when element duplication and allocator contracts permit it. Preserve any dependencies within cloned elements. A move transfers the cleanup obligation and makes the old binding unavailable until valid reinitialization.

## Operations

Operations below describe successful behavior. Mutating an owner requires writable access. Use [mathematical index checks](../language/arrays.md#index-values) against the current count. Transfer named move-only arguments with `move(value)`. A return of T transfers the old value without duplicating its resources.

| Operation | Effect |
| --- | --- |
| `count()`, `capacity()`, `is_empty()` | Return the live count, reserved slot count and whether count is zero |
| `data[i]`, `get(i)`, `get_mut(i)` | Apply [element access](../language/arrays.md#element-access) within the initialized prefix |
| `first()`, `last()` and mutable variants | Return a single-slot loan or `none` when empty |
| `data[r]`, `slice_mut(r)` | Select a shared or explicitly writable [subview](../language/slices.md#selecting-an-interval) |
| `iter()`, `iter_mut()`, `iter_copy()`, `into_iter()` | Apply the corresponding [traversal contract](iterators.md#four-traversal-modes) |
| `reserve(n)` | Ensure total capacity of at least n slots, with count unchanged |
| `reserve_additional(n)` | Ensure room for at least n further elements |
| `push(value)` | Append one initialized element |
| `pop()` | Return `some(last)` and shorten, or `none` when empty |
| `insert(i, value)` | Insert at `0 <= i <= count`, preserving relative order |
| `remove(i)` | Return slot i and shift the suffix to preserve order |
| `swap_remove(i)` | Return slot i, filling its place from the last slot if distinct |
| `replace(i, value)` | Exchange one live slot and return its old value without changing length |
| `truncate(n)` | Retain at most the first n elements and destroy the removed suffix |
| `clear()` | Destroy live elements exactly once and keep capacity |
| `shrink_to_fit()` | Request release of excess capacity while preserving live elements |
| `as_slice()`, `as_mut_slice()` | Borrow the initialized prefix with shared or exclusive access |
| `as_ptr()`, `as_mut_ptr()` | Borrow a bounded cursor over exactly the initialized prefix |

For removal or replacement require `0 <= i < count`. Validate the index **before** computing the last position, including on an empty container. From `[10, 20, 30, 40, 50]`, `swap_remove(1usz)` returns 20 and leaves `[10, 50, 30, 40]`. It needs a constant number of element transfers. Removing the last slot just transfers that slot. Avoid both self-move and duplicate destruction. No observer may see a hole in the live prefix. The [implementation cases](../reference_manual/container-iteration.md#removal-and-growth) include empty and singleton inputs.

## Structural mutation

An operation is structural if it can change the number, order, locations or backing storage of elements. Ordinary `push`, `pop`, `insert`, `remove`, `swap_remove`, `truncate`, `clear` and capacity operations that may relocate the storage require freedom from conflicting structural loans. In the first design, reject ordinary structural mutation while a dependent element borrow or traversal is live. Spare capacity alone cannot exempt `push`.

```text
var data = DynamicArray<i32>()
data.reserve(1024usz)
data.push(10i32)
data.push(20i32)
let old = data.as_slice()
data.push(30i32)                  # Error. old still needed below
let x = old[0]
```

Move the last read of `old` above the third push and the push becomes legal if no derivative, capture, worker or device still needs the loan. An independent scalar copy of the count creates no continuing borrow. A cursor that exposes the storage identity of an empty view can still depend on the allocation.

An element assignment or `replace` preserves structure. It must still satisfy slot permissions, initialization, value contracts and overlap checks. In particular a read loan covering the slot prohibits a conflicting replacement. A [future append writer](container-roadmap.md#controlled-append) would have a distinct, narrower contract.

## Growth limits

For current live count L, request n, element stride S and proposed capacity C, check all of the following before committing growth.

1. For `reserve_additional(n)` compute `L + n` with checked arithmetic or an equivalent proof. For `reserve(n)` use n directly and retain at least L slots.
2. Bound every growth intermediate, including rounding up to an allocation granule. A geometric policy may choose a factor such as 1.5 or 2 and a nonzero first allocation. The portable contract requires amortized constant element relocation work for successive ordinary appends. It fixes no particular growth factor.
3. Check `C * S`, allocator overhead, address range, mapping and alignment against target and allocator limits. Default wrapping integer arithmetic would be invalid here.
4. A whole-prefix pointer must represent both element and byte endpoints in `isize`. A prefix starting at zero needs `L * S` to fit the positive bound. A capacity promised usable through this interface must respect that limit for all future counts up to C. A representable `usize` count alone is insufficient.

Success preserves existing values and order. A failed operation must never publish an invalid prefix, lose a live owner or duplicate cleanup. Stronger rollback guarantees are [under discussion](container-roadmap.md#growth-and-failure).

## Relocation

| Capability | Question |
| --- | --- |
| `Copyable` | Can a second value be created while the first remains usable? |
| `Movable` | Can the value and ownership responsibility transfer? |
| `TriviallyRelocatable` | Can representation transfer followed by ending the source lifetime implement that move? |

These are separate questions. For example, a unique handle might move by representation transfer if its type contract permits that and it has no address-dependent state. The old bytes cease to denote a live owner. Do not copy its resource or run its old destructor again. Self-references, pinned registrations and live mappings require additional proof. Select a bulk operation only after checking representation, overlap, access modes, actual storage and [outstanding leases](../language/escape.md). The relocatability of a type cannot end a borrow of an instance.
