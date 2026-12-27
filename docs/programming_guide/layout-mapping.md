# Read a crop from a Morton surface

[Guide](README.md) · [Layout rules](../language/storage-layouts.md) · [Compiler checks](../reference_manual/layout-mapping.md)

## Choose what the algorithm needs

A shader that calls `texture.sample(sampler, uv)` can leave the texel layout opaque. A software renderer reading an exported surface needs the actual representation. Obtain a compatible mapping before decoding any bytes. Filtering, normalized coordinates and edge addressing still belong to the sampling operation.

Assume an explicitly mapped surface with four bytes per texel and a 4 × 4 Morton tile. X contributes bits 0 and 2, Y bits 1 and 3. The numbers below are **element offsets** for a 3 × 3 logical image. Dashes mark padding.

| Y / X | 0 | 1 | 2 | 3 |
| --- | --- | --- | --- | --- |
| 0 | 0 | 1 | 4 | — |
| 1 | 2 | 3 | 6 | — |
| 2 | 8 | 9 | 12 | — |
| 3 | — | — | — | — |

The final pixel starts at byte 48. A coordinate lookup at (3, 0) fails although its physical slot fits in the tile. The inverse lookup for byte 20 fails for the same reason. Byte 49 is inside a texel and cannot identify its start.

## Keep the parent's coordinates

Now use a **full** 4 × 4 image. Select the three pixels starting at (1, 0) in the first row.

| Local X | Parent coordinate | Element offset | Byte offset |
| --- | --- | --- | --- |
| 0 | (1, 0) | 1 | 4 |
| 1 | (2, 0) | 4 | 16 |
| 2 | (3, 0) | 5 | 20 |

The two steps are 12 and 4 bytes. Keep a mapped view. A single stride cannot describe this row. A linear buffer for these three texels needs a separate gather or a proof that a different mapping actually provides that sequence.

## Search in the requested order

Suppose both (2, 0) and (0, 1) match. Row order selects (2, 0) even though (0, 1) has a smaller Morton key. A parallel implementation can choose the minimum matching logical row index. Scheduling the crop in local Morton order changes neither the stored offsets nor the requested answer. See [the search example](../stdlib/README.md#which-pixel-is-first).
