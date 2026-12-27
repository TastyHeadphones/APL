# Track container growth and iterator loans

[Manual](README.md) · [Container rules](../stdlib/dynamic-arrays.md) · [Traversal rules](../stdlib/iterators.md) · [Reference cases](../../experiments/README.md#container-semantics)

## Owner and access facts

Keep the allocation and reclamation capability, live count, capacity, stride, alignment, address space, mapping, generation where needed and loan set. ASIL should describe the operation's structural effects, transferred resources, region of each loan and the source of each returned lifetime. An allocator type alone cannot distinguish two arenas. Specialize a generic algorithm on the view facts it uses.

Check outstanding dependencies before permitting structural mutation. A proof that the next push fits without reallocation cannot erase the ordinary API's loan rule. Last use includes captures, devices, yielded items and observable end positions. Mere exhaustion or destruction of an iterator cannot release an independent item that is still in use.

## Removal and growth

For `swap_remove(i)`, evaluate i once and validate it against the live count L before forming `L - 1`. Transfer ownership of the removed value to the result. If i differs from the last position, transfer the last value into the gap. Commit `L - 1` with the former final slot inactive. On success no obsolete slot is destroyed again. Verify empty, singleton, final, interior and move-only cases. A stable `remove` additionally preserves suffix order.

For `reserve_additional(n)`, validate `L + n` with checked arithmetic. For `reserve(n)`, compare n to the total reservation. Check growth intermediates, stride products, pointer endpoints, target limits and allocator alignment before allocation. An illustrative 32-bit target with four-byte slots can represent a count of 536,870,912 in `usize`. The corresponding 2,147,483,648-byte endpoint exceeds positive `isize`. No allocation is needed to test this case.

Make publication and cleanup explicit in AIR. Never treat spare slots as live values. Require type and instance proofs for representation transfer. Retire a relocated source exactly once and use its own allocator for reclamation. Preserve valid ownership on all failure paths. A [future strong guarantee](../stdlib/container-roadmap.md#growth-and-failure) would impose additional rollback requirements.

## Advance and cleanup

| Operation | Proof carried across `next()` |
| --- | --- |
| Shared traversal | Source stays live for dependent items |
| Copy traversal | Each item permits copying and retains its internal dependencies |
| Disjoint writable traversal | Remove the delivered footprint from all future output authority |
| Lending traversal | Suspend conflicting access to iterator state until the prior loan ends |
| Consuming traversal | Transfer the owner, update the unvisited suffix and reclaim it on early exit |

For a contiguous writable iterator a monotonic cursor and the original upper endpoint suffice. Preserve the loans of delivered slots independently of that cursor. For overlapping windows, use a per-step loan instead. A consuming iterator over a dynamic owner releases its allocation even on an empty traversal. A local `continue` cleans up the current binding. A `break` or return also cleans up the remaining traversal state. Run applicable deferred code while its dependencies are live.

## Test a device loan

Split 4,096 eight-byte slots at 2,048. The relative byte intervals are `[0, 16384)` and `[16384, 32768)`. A device can read the first while the host prepares the second if mappings, synchronization and maintenance regions permit it. An unaligned resource origin can make both intervals touch one maintenance granule. Compare the physical regions after expansion. A source-release event can end the first loan before the whole task finishes only under a [verified release contract](borrow-lifetimes.md). A structural mutation of the owner must still wait for all affected loans.
