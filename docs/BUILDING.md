# Building

> Fill in the marked steps with the exact commands you used before publishing.

## Requirements

- A Mac with Xcode (version: TODO)
- Meson and Ninja (Mesa's build system)
- An iOS device to run on. Tested on a device with an Apple A12 GPU (iOS version: TODO)

## 1. Get the sources

```sh
git clone https://github.com/liaojinxuan666-eng/KosmicKrisp-iOS.git
cd KosmicKrisp-iOS
```

## 2. Build the driver

Upstream builds the driver with the Meson option `-Dvulkan-drivers=kosmickrisp`.

```sh
# TODO: paste the exact meson setup / ninja commands and the iOS arm64 cross file used here
```

The result is `libvulkan_kosmickrisp.dylib`.

## 3. Embed it in the test app

The test app (`KosmicKrispTest`) loads the driver from `KosmicKrispTest.app/Frameworks/`.

1. Add `libvulkan_kosmickrisp.dylib` to the Xcode project.
2. Set it to **Embed & Sign**.
3. Make sure the app's signing team and bundle identifier are set to your own.

## 4. Run on a device

Select your device in Xcode and run. The app shows the Vulkan triangle at the top and the log at the
bottom; **Copy Log** copies the log to the clipboard. A healthy run matches the output in the
[README](../README.md#verified-on-device).

## Troubleshooting

TODO: list the issues you hit and how you fixed them.
