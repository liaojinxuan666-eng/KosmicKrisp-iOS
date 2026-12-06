# 构建说明

> 发布前，请把标注的步骤替换成你实际用过的准确命令。

## 环境要求

- 装有 Xcode 的 Mac（版本：TODO）
- Meson 和 Ninja（Mesa 的构建系统）
- 一台 iOS 真机。已在搭载 Apple A12 GPU 的设备上测试（iOS 版本：TODO）

## 1. 获取源码

```sh
git clone https://github.com/liaojinxuan666-eng/KosmicKrisp-iOS.git
cd KosmicKrisp-iOS
```

## 2. 编译驱动

上游使用 Meson 选项 `-Dvulkan-drivers=kosmickrisp` 来编译这个驱动。

```sh
# TODO：在这里贴出你实际使用的 meson setup / ninja 命令，以及 iOS arm64 交叉编译文件
```

产物是 `libvulkan_kosmickrisp.dylib`。

## 3. 嵌入测试 App

测试 App（`KosmicKrispTest`）会从 `KosmicKrispTest.app/Frameworks/` 加载驱动。

1. 把 `libvulkan_kosmickrisp.dylib` 加入 Xcode 工程。
2. 设置为 **Embed & Sign**。
3. 把签名团队和 Bundle Identifier 改成你自己的。

## 4. 在真机上运行

在 Xcode 里选中你的设备并运行。界面上方显示 Vulkan 三角形，下方是日志，点 **Copy Log** 可复制日志。正常运行的输出应与 [README](../README.zh-CN.md#真机验证结果) 一致。

## 常见问题

TODO：列出你遇到过的问题和解决方法。
