#!/usr/bin/env python3
from pathlib import Path
import re
import sys

mesa_dir = Path(sys.argv[1])

def patch_file(rel_path: str, old: str, new: str):
    p = mesa_dir / rel_path
    text = p.read_text(encoding="utf-8")
    if new in text:
        print(f"[skip] already adapted: {rel_path}")
        return
    if old not in text:
        raise RuntimeError(f"Pattern not found in {rel_path}:\n{old}")
    p.write_text(text.replace(old, new, 1), encoding="utf-8")
    print(f"[ok] adapted: {rel_path}")

# 1. wsi_common_metal_layer.m: iOS 的 CAMetalLayer 没有 displaySyncEnabled 属性
patch_file(
    "src/vulkan/wsi/wsi_common_metal_layer.m",
    "   metal_layer.displaySyncEnabled = !enable_immediate;",
    "#if !TARGET_OS_IPHONE\n"
    "   metal_layer.displaySyncEnabled = !enable_immediate;\n"
    "#else\n"
    "   (void)enable_immediate;\n"
    "#endif",
)

# 2. src/kosmickrisp/clc/meson.build: 交叉编译时使用 Stage 1 宿主机编出的 kk_clc
kk_clc_meson = mesa_dir / "src/kosmickrisp/clc/meson.build"
kk_text = kk_clc_meson.read_text(encoding="utf-8")
if "find_program('kk_clc'" not in kk_text:
    m = re.search(r"^(\w+)\s*=\s*executable\s*\(\s*'kk_clc'", kk_text, re.M)
    if not m:
        raise RuntimeError("Could not find kk_clc executable target in src/kosmickrisp/clc/meson.build")
    var_name = m.group(1)
    adapted = (
        "if get_option('precomp-compiler') == 'system'\n"
        f"  {var_name} = find_program('kk_clc', native : true)\n"
        "else\n"
        + "\n".join("  " + line for line in kk_text.splitlines())
        + "\nendif\n"
    )
    kk_clc_meson.write_text(adapted, encoding="utf-8")
    print(f"[ok] adapted: src/kosmickrisp/clc/meson.build (var={var_name})")
else:
    print("[skip] already adapted: src/kosmickrisp/clc/meson.build")

# 3. src/kosmickrisp/bridge/mtl_device.m: iOS 设备获取 + A12 (Apple5) 放行 + 去掉 macOS-only 多卡属性
mtl_dev = mesa_dir / "src/kosmickrisp/bridge/mtl_device.m"
dev_text = mtl_dev.read_text(encoding="utf-8")

# 3a. 设备枚举改为 iOS 走 MTLCreateSystemDefaultDevice 并放行 A12 (MTLGPUFamilyApple5)
old_enum = (
    "   NSArray<id<MTLDevice>> *devs = [MTLCopyAllDevices() autorelease];\n"
    "   uint32_t device_count = [devs count];\n"
    "\n"
    "   for (uint32_t i = 0u; i < device_count; ++i) {\n"
    "      if (@available(macOS 10.15, *)) {\n"
    "         if (!device && [devs[i] supportsFamily:MTLGPUFamilyMetal3]) {\n"
    "            device = (mtl_device *)[devs[i] retain];\n"
    "            break;\n"
    "         }\n"
    "      }\n"
    "   }"
)
new_enum = (
    "#if TARGET_OS_IPHONE\n"
    "   id<MTLDevice> default_dev = MTLCreateSystemDefaultDevice();\n"
    "   if (default_dev &&\n"
    "       ([default_dev supportsFamily:MTLGPUFamilyMetal3] ||\n"
    "        [default_dev supportsFamily:MTLGPUFamilyApple5])) {\n"
    "      device = (mtl_device *)default_dev;\n"
    "   } else if (default_dev) {\n"
    "      [default_dev release];\n"
    "   }\n"
    "#else\n"
    + old_enum
    + "\n#endif"
)
if old_enum in dev_text:
    dev_text = dev_text.replace(old_enum, new_enum, 1)

# 3b. device.architecture (iOS 17+) 加可用性保护
dev_text = re.sub(
    r"^(\s*)(\[device\.architecture\.name\s+getCString:[^\n]+)$",
    r'\1if (@available(iOS 17.0, macOS 14.0, *)) {\n'
    r'\1   \2\n'
    r'\1} else {\n'
    r'\1   snprintf(buffer, 256, "applegpu_ios");\n'
    r'\1}',
    dev_text,
    count=1,
    flags=re.M,
)

# 3c. peerGroupID / peerIndex (macOS 专属)
dev_text = dev_text.replace(
    "   return device.peerGroupID;",
    "#if TARGET_OS_IPHONE\n   return 0;\n#else\n   return device.peerGroupID;\n#endif",
    1,
)
dev_text = dev_text.replace(
    "   return device.peerIndex;",
    "#if TARGET_OS_IPHONE\n   return 0;\n#else\n   return device.peerIndex;\n#endif",
    1,
)

mtl_dev.write_text(dev_text, encoding="utf-8")
print("[ok] adapted: src/kosmickrisp/bridge/mtl_device.m")

# 4. src/kosmickrisp/bridge/mtl_library.m: mathMode / mathFloatingPointFunctions (iOS 18+) 兼容保护
patch_file(
    "src/kosmickrisp/bridge/mtl_library.m",
    "   comp_opts.mathMode = MTLMathModeSafe;\n"
    "   comp_opts.mathFloatingPointFunctions = MTLMathFloatingPointFunctionsPrecise;",
    "   if (@available(iOS 18.0, macOS 15.0, *)) {\n"
    "      comp_opts.mathMode = MTLMathModeSafe;\n"
    "      comp_opts.mathFloatingPointFunctions = MTLMathFloatingPointFunctionsPrecise;\n"
    "   } else {\n"
    "      comp_opts.fastMathEnabled = NO;\n"
    "   }",
)