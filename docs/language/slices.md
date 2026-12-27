# Contiguous slices and fixed shapes

[Fixed arrays](arrays.md#borrowing-a-slice) · [Bounded pointers](pointers.md#position-and-bounds) · [Dynamic arrays](../stdlib/dynamic-arrays.md) · [Examples](../programming_guide/slice-conversions.md) · [ASC checks](../reference_manual/slice-conversions.md)

**Design direction.** A slice borrows a contiguous sequence of live elements. Its length stays fixed for that view. It owns neither the allocation nor any spare capacity. The element stride is `bytewidth(T)`, including padding. The [positive-stride requirement](pointers.md#construction-and-access) applies at length zero too.

## Shared and exclusive views

| Property | `Slice<T>` | `MutSlice<T>` |
| --- | --- | --- |
| Access | Shared read | Exclusive read and write |
| Copy | Allowed, including `Slice<Buffer<i32>>` | Forbidden |
| Move | Allowed | Transfers the loan |
| Shared reborrow | Allowed | Suspends conflicting writes |
| Exclusive reborrow or `split_at_mut(k)` | Forbidden | Allowed with compatible loans |
| Change length or free storage | Forbidden | Forbidden |

A descriptor copy preserves every constraint on the referenced elements. It never copies a buffer or lengthens a borrow. Keep the element type and count, storage identity, byte and element bounds, access permissions and modes, address space, lifetime and provenance. Preserve mapping and memory-domain restrictions across calls. No allocator parameter is needed in the slice type. See [allocation identity](../stdlib/allocators.md#allocator-type-and-instance).

```text
var data = [10i32, 20i32, 30i32, 40i32]
let shared = data[1usz..<3usz]      # Slice<i32> even on writable data
let first = shared[0]               # 20, last use of shared
let window = data.slice_mut(1usz..=2usz)
window[0] = 100i32                  # Writes data[1]
window[1] = 200i32                  # Writes data[2]
```

`let` fixes the binding. The view determines element permissions. A [parameter mode](functions.md#passing-a-view) independently controls access to the descriptor. Apply [array access rules](arrays.md#index-values) to the visible count. An indexed value requires a copyable T. Use [`get(i)`](arrays.md#element-access) for a shared one-slot loan or `get_mut(i)` through an eligible writable view for an exclusive one. Both return `none` for a missing slot. The same one-slot rule applies to first and last element lookups. A borrowed view cannot yield ownership of a slot by moving it out.

## Selecting an interval

- `data.as_slice()` borrows the entire visible sequence. `data.as_mut_slice()` requests an exclusive writable loan of it.
- `data[r]` selects a shared view even when applied to a mutable source. `data.slice_mut(r)` explicitly requests writable access. Both forms apply to contiguous intervals of the outer elements.
- For `lo..<hi` require `0 <= lo <= hi <= count`. For `lo..=hi` require `0 <= lo <= hi < count`. Evaluate the range once and check its mathematical endpoints under the [index rules](arrays.md#index-values). A reversed interval cannot describe a forward subview.
- Count the selected elements in checked arithmetic. In `data[0u8..=255u8]` on a 256-element array, the count is `256usz`. Never form `255u8 + 1u8`. Preserve ordinary [range semantics](ranges.md#queries-and-counts) outside slicing.
- Rebase the result to index zero. For `data[32usz..<128usz][16usz..<32usz]` the authorized source slots are `[48, 64)`. The resulting pointer starts at slot 48 with bounds `(0sz, 16sz)`. A one-past cursor is legal. No dereference there is legal.

> A subview shall never recover access to storage excluded by its parent view.

Splitting an exclusive view at k gives two disjoint loans over `[0, k)` and `[k, count)`, including either empty endpoint. Suspend incompatible uses of the parent while children or their derivatives need the loan. Before handing the pieces to independent devices, check [mapping and maintenance granules](memory-domains.md#maintenance-granularity). A column or a Morton crop may require a [mapped view](storage-layouts.md).

## From a bounded pointer

For a readable bounded pointer p to T with `p.elembnd() = (L, U)` and `L <= 0 <= U`, start at the **current** element. Use the suffix up to the exclusive upper bound by default. To include a permitted prefix, reposition the original cursor explicitly with `p.offset(L)` first.

| Call | Result | Requested count |
| --- | --- | --- |
| `p.as_slice()` | `Slice<T>` | U |
| `p.as_slice(n)` | `Slice<T>` | n |
| `p.as_mut_slice()` | `MutSlice<T>` | U |
| `p.as_mut_slice(n)` | `MutSlice<T>` | n |
| `p.try_as_slice(n)` | `Slice<T>?` | n |
| `p.try_as_mut_slice(n)` | `MutSlice<T>?` | n |

Use a `usize` count. Compare the mathematical values before any potentially lossy conversion between `usize` and `isize`. For current byte position O and stride S require `0 <= n <= U` and the entire interval `[O, O + n * S)` within the loan. Check representability, alignment, element validity, initialization and access rights. Keep the backing owner and mapping live. A successful construction is a reborrow with no element allocation or copy.

For any valid i in the result, slot i denotes the same location as `p.offset(i)` with the displacement expressed in `isize`. This is a location relation even for noncopyable values or NaNs. From the new start, `s.as_ptr()` has element bounds `(0, n)` and byte bounds `(0, n * S)`. A writable view can supply an exclusive `as_mut_ptr()` under the same interval restrictions.

With unchanged mapping and lifetime, `s.as_ptr().as_slice()` recovers the visible sequence of a shared contiguous slice. In the other direction, `p.as_slice().as_ptr()` has bounds `(0, U)`. It recovers the original interval only when `L == 0`. Even in that case check the access mode separately. Converting a writable loan through a shared slice returns a read path.

Comparing `p.load()` and `s[0]` as values needs more evidence. Both reads must be legal, observe unchanged storage and use an equality relation that equates the observed value with itself. For instance, a NaN can fail that last condition. ASC may share the address calculation without equating all operations on the two paths.

```text
let data = Array<i32, 256>.repeat(0i32)
let p = data.as_ptr().offset(64sz)
let s = p.as_slice(32usz)
let q = s.as_ptr()

p.elembnd()                  # (-64sz, 192sz)
p.as_slice().count()         # 192usz
q.elembnd()                  # (0sz, 32sz)
p.same_location(q)           # true
p.offset(-1sz).load()        # Valid
q.offset(-1sz)               # Error. Lost prefix
q.offset(32sz).load()        # Error. One past the view
```

### Permission checks

| Source | Shared slice | Mutable slice |
| --- | --- | --- |
| Ordinary read | Yes | No |
| Exclusive read and write | Shared reborrow | Exclusive reborrow |
| Shared read and write | Only with compatible shared access | Requires an independent exclusivity proof |
| Write only | No | No. A mutable slice also permits reads. |
| Atomic, volatile or both | Only if the representation retains every mode | Also require exclusive writable access |
| Raw pointer | Establish a safe bounded loan first | Also establish exclusive write access |

Apply [access constraint monotonicity](access-modes.md#access-constraint-monotonicity). A plain slice of the payload may not silently discard an access discipline. A slice of declared `Atomic<T>` objects retains the object's restrictions. APIs for specialized views remain [open](../stdlib/container-roadmap.md#view-extensions). An initialized `Uninit<T>` wrapper can be viewed as such. Proving capacity never turns its contents into initialized T values.

## Empty views

`data[count..<count]` and `p.as_slice()` at the upper endpoint are valid with an empty authorized interval. For a live one-past cursor, `p.try_as_slice(0usz)` yields `some(empty_view)` and `p.try_as_slice(1usz)` yields `none`. A present empty view, an absent optional and a null raw address have distinct meanings.

> An empty access range does not imply the absence of a lifetime dependency.

A live cursor may still expose identity or position through [pointer comparisons](pointers.md#provenance-and-comparisons). Do not use an empty overlap test alone to permit destruction or reallocation. Track the last use that depends on storage. An independent count already copied into a scalar can outlive that storage.

## From a slice to a fixed array

A fixed shape requires an exact match between the visible count and the compile-time extent N. No conversion silently takes a prefix. Select `s[0usz..<4usz]` first if four elements of a longer slice are wanted.

| Call | Result | Semantics |
| --- | --- | --- |
| `s.as_array<N>()` | `ptr<Array<T, N>, read>` | Borrow one whole array |
| `s.as_mut_array<N>()` | `ptr<Array<T, N>, read_write>` | Exclusively borrow one whole array |
| `s.try_as_array<N>()` | `Optional<ptr<Array<T, N>, read>>` | Fallible shared borrow |
| `s.try_as_mut_array<N>()` | `Optional<ptr<Array<T, N>, read_write>>` | Fallible exclusive borrow |
| `s.to_array<N>()` | `Array<T, N>` | Produce an independent value |
| `s.try_to_array<N>()` | `Optional<Array<T, N>>` | Fallible independent value |

For a borrow, verify target alignment and full object size, contiguous initialized elements in the declared order, legal typed grouping, permissions and lifetime. A compatible initialized sequence can be grouped as a fixed array for the loan even when the owner is a dynamic array. Mutable forms require an exclusive writable view. Grouping preserves the existing elements and storage obligations without creating a second owner. A successful borrow has outer bounds `(0sz, 1sz)` and exactly one array's byte footprint. `q.as_slice()` on that pointer views **one row**. A by-value `q.load()` still requires a copyable row.

For value construction use the [array copy rules](arrays.md#whole-array-values). Copy eligible elements into an independent result, preserving loans inside copied values. No implicit clone or move out of borrowed slots. Apply copyability even for an empty row. ASC may eliminate the physical copy when all observations agree.

### Zero extent follows the storage rule

Assume `alignof(i32) == 4usz` and `bytewidth(i32) == 4usz`. A materialized `Array<i32, 0>` occupies [four bytes](alignment.md#fixed-array-layout). Its element view authorizes zero bytes. The same holds for a slice derived from the one-past pointer of a nonempty array.

```text
let row: Array<i32, 0> = []
let rows = Array<Array<i32, 0>, 16>.repeat(row)
let p = rows.as_ptr()                # ptr<Array<i32, 0>, read>
let saved = p.load()                 # OK. Reads one empty row object
let bad = saved[0]                   # Error. No inner integer

let s = row.as_slice()
let a = s.as_array<0>()              # Error. Needs four authorized bytes
let b = s.try_as_array<0>()          # none
let c = s.to_array<0>()              # OK. Constructs an independent empty row
let d = rows.as_slice().as_array<16>()  # OK. Sixteen row objects, 64 bytes
```

The pointer type is valid. The borrowed conversion promises a complete target object, so it cannot return a cursor with zero outer elements. Even knowledge of the original row's storage cannot restore authority lost in `s`. The general size check makes a special `N > 0` grammar restriction unnecessary.

## Fallible conversions

> A fallible operation may report an expected failure through its result type. It shall never weaken the static safety requirements of the operation.

An ordinary conversion diagnoses a statically established violation and checks unresolved value conditions before access. The corresponding `try_` conversion returns `none` on a declared value mismatch such as insufficient span or wrong count, even when known at compile time. An optional success carries the original lifetime. Invalid types, missing permissions, incompatible loans, escaped storage and discarded access modes remain errors. A failed conversion publishes no new loan. Preserve all [required checks](../compiler/memory-verification.md#verification-budgets) regardless of diagnostic settings.
