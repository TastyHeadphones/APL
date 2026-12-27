# Borrow a window and check a tile shape

[Guide](README.md) · [Slice rules](../language/slices.md) · [Compiler checks](../reference_manual/slice-conversions.md)

## Choose the start and length

```text
let data = [10i32, 20i32, 30i32, 40i32]
let p = data.as_ptr().offset(1sz)
let tail = p.as_slice()               # [20, 30, 40]
let pair = p.as_slice(2usz)           # [20, 30]
let q = pair.as_ptr()
let last = q.offset(1sz).load()       # 30
```

`p` and `q` refer to the same 20. Only p can move back to 10 or read 40. Use `p.try_as_slice(n)` for a length supplied by the caller. At the end of the array, requesting zero elements succeeds and requesting one returns `none`.

```text
@borrows(p)
fn make_view(p: ptr<i32>) -> Slice<i32> {
    p.as_slice()
}
```

The result depends on the caller's storage. Returning a view of a local array would leave no live owner. Use an owned result for that case.

## Recover a static shape

Suppose `process_tile` accepts `ptr<Array<f32, 16>, read>` and `process_tail` accepts `Slice<f32>`. Both return `unit`.

```text
fn process(data: Slice<f32>) -> unit {
    match (data.try_as_array<16>()) {
        some(tile) => process_tile(tile)
        none => process_tail(data)
    }
}
```

The specialized path borrows one complete tile. A count of 17 takes the fallback even when the first 16 elements are usable. Select `data[0usz..<16usz]` explicitly for a prefix. A 64-byte footprint alone cannot guarantee 64-byte alignment. Use `to_array<16>()` for an independent value if the elements can be copied.

## Edit two disjoint regions

```text
var pixels = [0i32, 0i32, 0i32, 0i32]
let view = pixels.slice_mut(0usz..<4usz)
let (left, right) = view.split_at_mut(2usz)
left[1] = 7i32
right[0] = 9i32
# Last use of both loans. pixels now contains [0, 7, 9, 0].
```

Ordinary `pixels[0usz..<4usz]` gives a shared view. The explicit mutable operation establishes the write loan. A `let` binding keeps that view fixed while its elements remain writable.

## Check the empty case

An empty slice is useful as a valid tail. It authorizes zero element bytes. `try_as_array<0>()` returns `none` when a materialized empty row needs storage. `to_array<0>()` can construct an independent empty row of a copyable type. To borrow an existing row object, keep its original [array-of-rows pointer](../language/slices.md#zero-extent-follows-the-storage-rule).
