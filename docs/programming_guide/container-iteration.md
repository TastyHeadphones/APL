# Grow an array and keep its loans valid

[Guide](README.md) · [Dynamic arrays](../stdlib/dynamic-arrays.md) · [Iterator protocols](../stdlib/iterators.md) · [Compiler checks](../reference_manual/container-iteration.md)

## Allocate once and pass a slice

```text
var jobs = DynamicArray<i32>()
jobs.reserve(64usz)
jobs.push(10i32)
jobs.push(20i32)
jobs.push(30i32)
let batch = jobs.as_slice()
let last = batch[2]               # 30, last use of batch
jobs.push(40i32)
```

A consumer of `Slice<i32>` can process the three live elements regardless of which allocator supplied them. Moving the fourth push above the read of `batch[2]` violates the structural borrowing rule even if 64 slots have already been reserved. A GPU still reading the batch also keeps that loan live until the [input release event](borrow-lifetimes.md).

## Choose which order to keep

Starting with `[10, 20, 30, 40]`, both operations return 20.

| Call | Remaining elements | Work |
| --- | --- | --- |
| `jobs.remove(1usz)` | `[10, 30, 40]` | Shift the later jobs forward |
| `jobs.swap_remove(1usz)` | `[10, 40, 30]` | Move the last job into the gap |

Use the first for a queue with observable ordering. The second suits an unordered work list. Both transfer the removed value. `clear()` destroys the remaining jobs and keeps the reservation. Use `move(jobs)` to transfer the container and `jobs.clone()` for an independent duplicate when supported.

## Keep a delivered element alive

```text
var jobs = DynamicArray<i32>()
jobs.push(10i32)
var it = jobs.iter_mut()
match (it.next()) {
    some(x) => {
        let done = it.next().is_none()    # true
        x.store(42i32)
    }
    none => unit
}
jobs.clear()                       # OK after the final use of x and it
```

Calling `clear()` before the store would invalidate x. An ordinary mutable iterator can deliver multiple disjoint slots. A [lending iterator](../stdlib/iterators.md#lending-iterators) over overlapping writable windows requires the previous window's conflicting uses to finish before the next advance.

Use `foreach copy` for independent copies of copyable items. Use `foreach move` when the loop should consume the collection, including responsibility for any unvisited suffix on early exit.
