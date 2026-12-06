# KosmicKrisp-iOS

**在真实 iPhone GPU 上运行 Vulkan 1.3。** 这是 [KosmicKrisp](https://docs.mesa3d.org/drivers/kosmickrisp.html)（Mesa 里的 Vulkan 转 Metal 驱动）的 iOS 移植版。

[English](README.md) · [构建说明](docs/BUILDING.zh-CN.md) · [许可证](LICENSE) · [致谢与声明](NOTICE.md)

<p align="center">
  <img src="docs/images/triangle.png" width="320" alt="KosmicKrisp 在 Apple A12 GPU 上以 60 FPS 渲染的 Vulkan 三角形">
</p>

## 这是什么

KosmicKrisp 在 Apple 芯片上把 Vulkan 调用翻译成 Metal，是 Mesa 的一部分，采用 MIT 协议。

本仓库让它在 iOS 上跑起来。在搭载 Apple A12 GPU 的真机上，Vulkan 的**计算**和**图形**两条路径都已跑通，测试 App 稳定在 60 FPS。

## 真机验证结果

| 检查项 | 结果 |
| --- | --- |
| `vkCreateInstance` | 通过 |
| 物理设备枚举（Apple A12 GPU，Vulkan API 1.3.354） | 通过 |
| `VkDevice` 与主机可见存储缓冲区 | 通过 |
| 计算管线调度（输出与预期值一致） | 通过 |
| 通过 `VK_EXT_metal_surface` 的 WSI，3 张图的交换链 | 通过 |
| 图形管线（NIR 到 MSL 到 GPU）与三角形渲染 | 通过，60 FPS |

测试 App 输出：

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

## 工作原理

```text
Vulkan 应用 -> KosmicKrisp（Mesa Vulkan 运行时）-> NIR -> Metal Shading Language -> Metal -> Apple GPU
```

测试 App 从自己的 `Frameworks/` 目录加载 `libvulkan_kosmickrisp.dylib`，把它当作 Vulkan ICD 使用。

## 快速开始

见 [docs/BUILDING.zh-CN.md](docs/BUILDING.zh-CN.md)。

## 当前状态

这是一个早期移植版本，目前只记录了上面列出的检查项。欢迎提交贡献、问题反馈，以及在其他设备上的测试结果。

## 与上游的关系

本项目基于 [Mesa](https://www.mesa3d.org/) 中的 KosmicKrisp，该驱动由 LunarG 设计并实现。上游 Mesa 也在推进 iOS 支持，官方进展请以 Mesa 代码树为准。适合上游的改动，计划回馈给 Mesa。

## 许可证

MIT。本仓库自身的改动见 [LICENSE](LICENSE)，上游致谢和第三方声明见 [NOTICE.md](NOTICE.md)。

Vulkan 是 Khronos Group 的注册商标；Apple、iOS、Metal 是 Apple Inc. 的商标。本项目与 LunarG、Khronos、Apple 无隶属关系，也未获得其背书。
