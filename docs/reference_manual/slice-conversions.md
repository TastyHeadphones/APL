# Verify bounded views and recover fixed shapes

[Manual](README.md) · [AL rules](../language/slices.md) · [Guide](../programming_guide/slice-conversions.md) · [Reference cases](../../experiments/README.md#container-semantics)

## Construction

1. Evaluate the source and length once in source order. Resolve static type eligibility, permission, lifetime, access discipline and borrowing obligations. Record cleanup on every edge.
2. Model the parent interval as `[B, E)` with current position O. For a suffix conversion take `n = (E - O) / S` using the positive whole-element stride S. For an explicit count, compare before narrowing. A subtraction-based check can use `n <= (E - O) / S` after verifying the cursor. Preserve representability of offsets and byte bounds.
3. Establish that `[O, O + n * S)` contains authorized, aligned and initialized objects of the right type. Array range selection must first validate the outer endpoints. A closed u8 interval ending at 255 can have 256 elements.
4. Bind the result to that exact interval and source lifetime. Keep storage identity, provenance, permission, mapping and initialization dependencies. A shared descriptor can be copied without copying elements. An exclusive descriptor transfers or reborrows the loan.
5. On a declared value mismatch, lower `try_` to absence. On the required path issue a diagnostic for a known violation, otherwise retain the check. A static access violation cannot become a permitted `none`. No loan escapes the failure edge.

## ASIL example

For `p = data.as_ptr().offset(64sz)` on 256 four-byte integers, `p.as_slice(32usz)` starts at byte 256 of its array. This illustrative summary after success uses allocation-relative byte endpoints and cursor-relative bounds.

```json
{
  "source": "data",
  "storage": "S2048",
  "provenance": "data.loan",
  "address_space": "host",
  "mode": "ordinary",
  "permission": "read",
  "type": "Slice<i32>",
  "count": 32,
  "stride_bytes": 4,
  "authorized_bytes": [256, 384],
  "relative_byte_bounds": [0, 128],
  "relative_element_bounds": [0, 32],
  "initialized_bytes": [256, 384],
  "borrowed_from": "p",
  "valid_until": "last dependent use within source lifetime"
}
```

An AIR implementation can share an internal bounded cursor representation for pointers and slices. The slice always starts at its lower bound. After conversion back, the new pointer has lost access to the prefix and any excluded suffix. Reuse an address calculation if valid. Keep authorization facts separate from address equality. Emit runtime metadata only where required. No fixed ABI follows from this example.

## Refine the shape

For a target `A = Array<T, N>` check exact count, full `bytewidth(A)`, `alignof(A)`, the declared element order, compatible typed access, initialization and the required loan. A successful `try_as_array<32>()` above proves one A with bounds `(0sz, 1sz)` spanning 128 bytes. It does not prove a 128-byte alignment. Propagate the known shape only along dominated success paths within that loan. Preserve the count and permission checks on other paths. Use the independent [wide access checks](array-values.md) before vectorizing.

| Input | Expected result |
| --- | --- |
| 32 live elements, requested 16 | Fallible borrow fails even when the first 16 fit |
| 32 reserved slots with three live elements | Readable pointer ends at slot 3 |
| One-past cursor and count zero | Present empty slice, no read or extension of its lifetime |
| Empty element slice, four-byte empty row | Fallible row borrow fails, required borrow rejected or checked, copying a permitted empty value succeeds |
| Sixteen such row objects | A 64-byte outer view with 16 valid rows and no inner integers |
| Same location with different bounds | Retain separate offsets, lifetime proofs and [end tests](../stdlib/iterators.md#end-positions) |

An optimizer that elides an empty object's storage must still evaluate authorization using the source-level size. Eliminating a materialization cannot turn failure into success.
