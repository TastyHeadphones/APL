# Lower mapped views without changing traversal

[Manual](README.md) · [Layout semantics](../language/storage-layouts.md) · [Worked crop](../programming_guide/layout-mapping.md) · [Reference cases](../../experiments/README.md#layout-mapping)

## Select a legal path

Carry the logical domain, parent coordinate transform, layout capability and observable traversal separately from the dispatch preference. Record resource identity and mapping validity. Preserve sampling operations and their sampler, coordinates, derivative or level selection and numeric contract in AIR-H. A compatible SPIR-V backend can choose an image sampling operation without synthesizing a byte offset. A software backend needs a readable representation and the complete sampling semantics. Never infer a native texture's byte layout from dispatch capabilities.

For an explicit mapping, evaluate indices once, verify each transformed axis, calculate addresses with checked target-width arithmetic and prove the full footprint. A proven affine map can use induction variables. A known Morton mapping can use interleaved bits, tile lookup or a target instruction. Test the mapping, independent of how work is issued. Include changes in layout parameters and subview transforms in the dependencies of specialized code.

## Inverse checks

For the X-even example with four-byte texels, the logical image is 3 × 3 inside a 4 × 4 envelope. Subtract the declared base and require a whole-element offset. Reject positions outside the envelope before deinterleaving to avoid dropping high bits. Check the logical domain again to exclude padding. Restore view-relative indices by reversing each origin and step with exact divisibility and domain checks.

| Byte offset | Result | Reason |
| --- | --- | --- |
| 48 | `some((2usz, 2usz))` | Morton key 12 |
| 20 | `none` | Key 5 decodes to (3, 0) in padding |
| 49 | `none` | Interior byte |
| 64 | `none` | Outside the allocation |

For a crop of a full 4 × 4 image starting at (1, 0), local (1, 0) maps to parent (2, 0) at byte 16. Byte 0 still denotes a valid parent texel but has no corresponding child coordinate. A step of two further excludes skipped texels. Check both directions of the round trip, including empty axes and 3D images.

## Alias and optimization proof

Distinct starts are insufficient. Two four-byte footprints beginning at offsets 0 and 2 overlap. Even disjoint local offsets can alias through resource mappings. Compare actual authorized footprints and memory domains. For parallel writable results require disjoint access or an appropriate synchronization and access contract. A lending iterator can serialize conflicting writable windows.

Do not infer a linear load from a rectangular logical domain. A bounding box can include gaps, padding and cells excluded by a crop. A bulk load requires proof of alignment, authorization, initialization and access discipline for the complete operation. Preserve logical order for observable callbacks, first-match selection, short-circuiting and any order-sensitive reduction.
