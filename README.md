# KosmicKrisp-iOS

**Vulkan 1.3 on a real iPhone GPU.** An iOS port of [KosmicKrisp](https://docs.mesa3d.org/drivers/kosmickrisp.html), the Vulkan-to-Metal driver in Mesa.

[简体中文](README.zh-CN.md) · [Building](docs/BUILDING.md) · [License](LICENSE) · [Notice](NOTICE.md)

<p align="center">
  <img src="docs/images/triangle.png" width="320" alt="Vulkan triangle rendered by KosmicKrisp on an Apple A12 GPU at 60 FPS">
</p>

## What this is

KosmicKrisp translates Vulkan calls into Metal on Apple silicon. It is part of Mesa and released under the MIT license.

This repository gets it running on iOS. On a physical device with an Apple A12 GPU, both the Vulkan **compute** path and the Vulkan **graphics** path work, and a test app renders at a steady 60 FPS.

## Verified on device

| Check | Result |
| --- | --- |
| `vkCreateInstance` | Pass |
| Physical device enumeration (Apple A12 GPU, Vulkan API 1.3.354) | Pass |
| `VkDevice` and host-visible storage buffer | Pass |
| Compute pipeline dispatch (output matches expected values) | Pass |
| WSI through `VK_EXT_metal_surface`, 3-image swapchain | Pass |
| Graphics pipeline (NIR to MSL to GPU) and triangle rendering | Pass, 60 FPS |

Output from the test app:

```text
[PASS] Step 1: vkCreateInstance succeeded
[PASS] Step 2: Found 1 GPU(s)
        GPU Name    : Apple A12 GPU
        API Version : 1.3.354
[PASS] Step 3: VkDevice + Storage Buffer ready (input: 1, 2, 3, 4)
        GPU Output  : 17, 27, 37, 47 (expected: 17, 27, 37, 47)
[PASS] Step 4: ALL CHECKS PASSED ON REAL iOS GPU!
[GFX PASS] VK_EXT_metal_surface created
[GFX PASS] Swapchain created (3 images)
[GFX PASS] Graphics Pipeline built (NIR -> MSL -> A12 GPU)
```

## How it works

```text
Vulkan app -> KosmicKrisp (Mesa Vulkan runtime) -> NIR -> Metal Shading Language -> Metal -> Apple GPU
```

The test app loads `libvulkan_kosmickrisp.dylib` from its own `Frameworks/` directory and uses it as the Vulkan ICD.

## Quick start

See [docs/BUILDING.md](docs/BUILDING.md).

## Status

This is an early port. Only the checks listed above are documented so far. Contributions, bug reports and test results from other devices are welcome.

## Relationship to upstream

This project builds on KosmicKrisp in [Mesa](https://www.mesa3d.org/), which was designed and implemented by LunarG. Upstream Mesa is also working on iOS support, so check the Mesa tree for the official status. Changes that make sense upstream are intended to be offered back to Mesa.

## License

MIT. See [LICENSE](LICENSE) for this repository's changes and [NOTICE.md](NOTICE.md) for upstream credits and third-party notices.

Vulkan is a registered trademark of the Khronos Group. Apple, iOS and Metal are trademarks of Apple Inc. This project is not affiliated with or endorsed by LunarG, Khronos or Apple.
