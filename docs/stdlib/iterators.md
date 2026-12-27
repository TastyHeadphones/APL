# Iteration and outstanding borrows

[Standard library](README.md#three-layers) · [Collection traversal](../language/control-flow.md#collection-traversal) · [Reborrowing](../language/ownership.md#reborrowing-and-splitting) · [Compiler checks](../reference_manual/container-iteration.md)

> Ownership determines who manages storage. Borrowing determines who may access it. Iteration determines how that access progresses.

## Four traversal modes

A standard iterator advances with `next()`. It returns `some(item)` when successful and `none` at exhaustion. Once a standard container iterator returns `none`, further calls return `none`. No element may be read to test for completion. An implementation may lower an iteration to direct element operations and an end test.

| AL form | Library operation | Logical `next()` result | Source obligation |
| --- | --- | --- | --- |
| `foreach x in data` | `data.iter()` | `ptr<T, read>?` | Shared access to the elements |
| `foreach mut x in data` | `data.iter_mut()` | `ptr<T, read_write>?` | Writable, disjoint element loans |
| `foreach copy x in data` | `data.iter_copy()` | `T?` | Copyable elements, with dependencies preserved |
| `foreach move x in data` | `data.into_iter()` | `T?` | Consume the owner before the first visit |

The first two loop bindings expose the borrowed element. Their logical pointers describe access and need no physical pointer object. An empty traversal still checks type eligibility. A borrowed slice cannot give away ownership of its backing slots. Repeated traversal of an immutable range and advancing a stateful iterator are separate operations.

Evaluate the collection once. Keep any [backing temporaries](../language/temporary-objects.md#traversal-scope) through traversal cleanup. A local `continue` ends the iteration binding and its body cleanups. A transfer leaving the traversal also releases its remaining resources. A [consuming iterator](../language/arrays.md#consuming-traversal) owns the unvisited suffix, including the eventual reclamation of dynamic storage through the right allocator. Destroy only values still owned on that exit. Even an empty dynamic array can own reserved storage.

## Disjoint mutable elements

```text
var data = [10i32, 20i32, 30i32, 40i32]
var it = data.iter_mut()
let a = it.next() ?? abort()
let b = it.next() ?? abort()
a.store(100i32)
b.store(200i32)
```

Assume `abort: fn() -> never`. [Coalescing](../language/optional.md#matching-and-defaults) consumes the temporary optional and transfers its exclusive payload. In this example both slots exist. Each pointer has relative bounds `(0sz, 1sz)`. The first cannot step into the second element and dereference it. Each successful step splits the remaining exclusive region into a delivered slot and the new remainder.

For N contiguous elements, before visit i the iterator owns access to `[i, N)`. It hands off `[i, i + 1)` and keeps `[i + 1, N)`. The temporary exclusive access needed to advance the iterator ends separately from the loan of the element. The latter depends on the backing storage. This permits the first two outputs to coexist.

Duplicating the cursor would duplicate access to its remainder. A mutable iterator, mutable lending iterator or consuming iterator must transfer its exclusive state on move. Reject copying such state. A shared or copying iterator may be copied only if all its captured state permits it. The copyability of the **item** alone cannot answer this question.

## Lending iterators

A `LendingIterator` can return a view tied to the current borrow of the iterator itself. For a mutable sliding window of width three, the first two output intervals are `[0, 3)` and `[1, 4)`. Advancing while an incompatible borrowed window remains live would allow two writes to the same slot.

```text
var data = [10i32, 20i32, 30i32, 40i32, 50i32]
var windows = data.windows_mut(3usz)
let first = windows.next() ?? abort()
first[1] = 100i32               # Last use of this loan
let second = windows.next() ?? abort()
second[0] = 200i32              # Same backing slot, later loan
```

Moving the first write below the second `next()` makes the advance illegal. Reusing an internal staging buffer has the same lifetime issue. The protocol distinction is part of the design. The exact window API and generic lifetime syntax are proposals. ASIL must distinguish a result borrowing from the source region from one tied to the current iterator state.

## End positions

> The end position of a cursor is relative to its traversal domain. Address equality alone cannot establish equivalent traversal state.

```text
let data = Array<i32, 8>.repeat(0i32)
let p = data.get(5u8).value().offset(1sz)
let q = data.as_ptr().offset(6sz)

p.same_location(q)        # true
p.elembnd()               # (-1sz, 0sz)
q.elembnd()               # (-6sz, 2sz)
p.as_slice().count()      # 0usz
q.as_slice().count()      # 2usz
```

A contiguous traversal can use a one-past cursor in its own domain. A reversed sequence, a Morton traversal or a generator can instead carry a logical end state. A query such as `is_end()` must use that state. Its exact API remains open. A sentinel need not have a dereferenceable address or a valid inverse layout mapping.

> Iterator exhaustion shall not invalidate or prematurely terminate outstanding borrows produced by that iterator.

After handing off the only element of a dynamic array, the iterator may be exhausted while the caller still holds a writable pointer to it. Reject `clear()` before the final dependent store. Dropping the cursor alone cannot end the delivered loan. A captured or submitted item also follows the [escape contract](../language/escape.md#escape-paths).
