# Layout mapping and multidimensional views

[Default array layout](alignment.md#fixed-array-layout) · [Slices](slices.md) · [Traversal](ranges.md#ordered-traversal) · [Dispatch](../compiler/dispatch-order.md#three-independent-choices) · [Worked examples](../programming_guide/layout-mapping.md)

## Three independent choices

| Choice | Governs | Example |
| --- | --- | --- |
| Storage layout | How an element coordinate maps to storage | Texels in a padded Morton surface |
| Dispatch order | How work is assigned or issued | Tiled workgroups in linear order |
| Iteration order | The logical order observable by the program | Return the first match in row order |

All three can differ. An explicit traversal request cannot relayout existing bytes. A dispatch hint supplies no traversal, visibility or synchronization guarantee. Default fixed arrays keep their row-major layout unless an explicit layout contract supplies another representation.

## Layout capabilities

| Capability | Forward operation | Inverse operation |
| --- | --- | --- |
| Opaque layout | Resource operations delegate addressing to the target | No public address mapping required |
| Explicit layout | A specified map converts a valid coordinate to a byte offset | Depends on the mapping contract |
| Invertible layout | An explicit map | A unique inverse on valid element starts in this view |

Opaque resources can expose sampling without exposing a CPU address. Preserve `texture.sample(sampler, uv)`, the resource, sampler, coordinate convention and numerical requirements through ASIL and AIR-H. A schedule can select compatible hardware sampling or expand the operation for software with an accessible representation. Software may need address modes, mip selection, texel addressing and filtering. Only the addressing step uses the storage map. Opaque native bytes require an authorized mapping or conversion before a software reader can interpret them. The [profile lowering example](../compiler/profile-lowering.md#one-domain-two-implementations) shows how the resource binding and dispatch descriptor can change independently of the shader.

### View families

| View | Elements addressed |
| --- | --- |
| `Slice<T>`, `MutSlice<T>` | One contiguous outer sequence with stride `bytewidth(T)` |
| `StridedSlice<T>`, `MutStridedSlice<T>` | One sequence with a fixed step |
| `TensorView<T, Rank>` | A multidimensional domain with a retained mapping |
| `TensorView<T, Rank, Layout>` | A mapping exposed by the type, for example `RowMajor`, `ColumnMajor`, `Morton2D`, `Morton3D` or `TiledLayout<16, 16>` |

A fixed-array index follows declaration order with the innermost axis fastest in default storage. A range domain visits axis zero fastest by default. For an image indexed as `image[y, x]` with a domain `(x, y)`, bind the coordinates explicitly.

The families describe design intent. A multidimensional strided selection retains a coordinate transform and its parent layout. Logical steps alone cannot replace that map. Generic syntax, constructors, access qualifiers and layout descriptors for mapped views remain [future interface work](../stdlib/container-roadmap.md#view-extensions). A column in an ordinary 1920-wide matrix of four-byte elements has step 7680 bytes. A row of a Morton surface can have nonconstant steps. Neither generally qualifies as a contiguous slice. A view may narrow authority, never recover discarded cells or grant access to holes.

## Forward and inverse mapping

For a valid logical coordinate c, `layout.map(c)` gives an element's start in bytes relative to the declared resource origin. An affine layout uses `F(c) = B + sum(c[i] * stride[i])` with byte displacements. Validate each axis and the entire byte footprint with checked arithmetic. The resource's physical shape, tile sizes, padding and mapping parameters must be available when needed.

For a layout supporting inversion, `layout.try_unmap(offset)` gives an optional coordinate in the current view. An offset outside the domain, in padding, within an element away from its start or excluded by a crop or step yields `none`. A mapping with ambiguous preimages cannot claim a unique inverse. Capability absence does not authorize an arbitrary coordinate.

For every valid c in an invertible view, `try_unmap(map(c)) == some(c)`. For every successful inverse, remapping the returned coordinate must reproduce the input offset. These are statements about coordinates and byte offsets. They do not reconstruct an authorized pointer from an integer.

### Subview composition

Keep the parent's map F. For a view with origin o, logical step s and shape D, the child map is

$$
F_{\mathrm{view}}(i) = F(o + s \odot i), \qquad 0 \le i_k < D_k.
$$

Here multiplication is componentwise. Check both the child and transformed parent coordinates. Repeat for nested subviews. For inverse mapping with nonzero steps, first invert the parent, subtract the origin, require exact divisibility on every axis, then check the resulting indices against the child shape. Broadcast dimensions with zero step require separate uniqueness evidence. An empty domain has no legal coordinate.

A local dispatch may restart Morton **visitation** at its own origin. A subview of existing Morton **storage** must compose with the original representation. For an X-even Morton map, the first row starts at element offsets 0, 1, 4, 5. Cropping from X = 1 gives 1, 4, 5. Restarting the interleave at zero and adding one would give 1, 2, 5 and read another row.

## Properties for access analysis

| Query sketch | Required fact |
| --- | --- |
| `is_contiguous()` | Adjacent elements in the specified logical order have exactly one positive element stride |
| `is_affine()` | A constant base and per-axis strides implement the map |
| `is_injective()` | Distinct coordinates have distinct start offsets |
| `is_non_overlapping()` | Every pair of distinct elements has disjoint complete storage footprints |
| `supports_inverse_mapping()` | The layout supplies an inverse on its valid image |

Check properties for the actual view and backing storage, including aliases. Distinct starts alone do not prove disjoint footprints. Two four-byte objects starting at bytes 0 and 2 would overlap even if the mapping were injective. Check alignment independently. With four-byte elements, `F(x, y) = 4 * (x + y)` on a 2 × 2 domain maps both (1, 0) and (0, 1) to byte 4. Such sharing can support read-only access. Independent exclusive outputs require proof of non-overlap or an alternative such as [sequential lending](../stdlib/iterators.md#lending-iterators). Concurrent updates also require the relevant [memory and synchronization guarantees](memory-domains.md). See the [compiler checks](../reference_manual/layout-mapping.md) for proof boundaries.
