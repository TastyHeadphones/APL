# Take a routine from a workstation to firmware

[Guide](README.md) · [Profile catalog](../compiler/target-profiles.md#candidate-catalog) · [Resource contracts](../language/resource-contracts.md) · [Compiler view](../reference_manual/target-profiles.md)

You have a table of 256 unsigned samples. Read a sample by channel and scale it by a 64-bit gain. Start with a hosted CPU reference. The firmware must keep running while its flash storage is unavailable.

## Start with the arithmetic

```text
var samples = Array<u32, 256>.repeat(0u32)

fn scaled_sample(channel: u8, gain: u64) -> u64 {
    u64(samples[channel]) * gain
}
```

Assume the samples have been populated and no writer conflicts with this call. Every `u8` index fits. With sample 7 and gain 9 the result is 63. The widening is explicit. The multiplication uses the [proposed wrapping rule](../language/operators.md#operator-mapping) even when a small processor needs many instructions.

Ask for `cpu.hosted` for the reference and `cpu.freestanding` with the actual board description for firmware. These proposed commands illustrate the choices.

```sh
asc samples.al --profile cpu.hosted -emit-asil
asc samples.al --profile cpu.freestanding --target boardA.rev2 -emit-air
```

Check `target.supports_uint(64)` before relying on that type in a specialized configuration. `target.supports_native_mul(u64)` answers a narrower question. A legal expansion can preserve the same result. A helper that needs an unavailable runtime cannot.

## State the firmware requirements

In the firmware version, replace the declarations with the following sketch.

```text
@place(memory.dtcm)
@align(32)
var samples = Array<u32, 256>.repeat(0u32)

@place(memory.itcm)
@resident(memory.itcm)
@no_runtime_call
fn scaled_sample(channel: u8, gain: u64) -> u64 {
    u64(samples[channel]) * gain
}
```

The table requires 1,024 bytes on a board with four-byte `u32` storage. Check the placement of every additional data access, including stack and constants. Add [`@data_access`](../language/resource-contracts.md#code-and-data-placement) when the allowed regions must be enforced explicitly.

A multiply helper in flash fails both the residency and runtime-call requirements. Look for a suitable inline implementation. If the region is only a performance preference for another routine, use `@prefer(memory.fast_code)` there.

## Read the deployment report

Find the [load source, runtime address and action](../compiler/memory-placement.md#load-address-and-execution-address) for each section. Confirm the loader copies the handler before enabling its entry and initializes the table before use. Check the final linked paths, permissions, available stack and backing dependencies. A report that the entry itself fits cannot tell you where a helper runs.

Try the [placement checks](../../experiments/README.md#deployment-checks) to see a hidden helper and two byte-disjoint sections that cannot share one protection page.
