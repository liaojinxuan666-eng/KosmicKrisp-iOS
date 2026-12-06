#!/usr/bin/env python3
from pathlib import Path
import re
import sys

mesa_dir = Path(sys.argv[1])

def patch_regex(rel_path: str, pattern: str, repl: str, label: str, required: bool = True):
    p = mesa_dir / rel_path
    text = p.read_text(encoding="utf-8")
    new_text, count = re.subn(pattern, repl, text, count=1, flags=re.M)
    if count == 0:
        if required:
            raise RuntimeError(f"[{label}] Pattern not found in {rel_path}")
        print(f"[skip] {label} not matched in {rel_path}")
        return
    p.write_text(new_text, encoding="utf-8")
    print(f"[ok] {label}: {rel_path}")

# 1. wsi_common_metal_layer.m: iOS 的 CAMetalLayer 没有 displaySyncEnabled 属性
patch_regex(
    "src/vulkan/wsi/wsi_common_metal_layer.m",
    r"^([ \t]*)(metal_layer\.displaySyncEnabled\s*=\s*!enable_immediate;)",
    r"#if !TARGET_OS_IPHONE\n\1\2\n#else\n\1(void)enable_immediate;\n#endif",
    "wsi displaySyncEnabled",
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
    print(f"[ok] kk_clc host override: src/kosmickrisp/clc/meson.build (var={var_name})")

# 3. src/kosmickrisp/bridge/mtl_device.m
# 3a. 设备枚举改为 iOS 走 MTLCreateSystemDefaultDevice 并放行 A12 (MTLGPUFamilyApple5)
patch_regex(
    "src/kosmickrisp/bridge/mtl_device.m",
    r"([ \t]*NSArray<id<MTLDevice>>\s*\*devs\s*=\s*\[MTLCopyAllDevices\(\)\s*autorelease\];[\s\S]*?break;\s*\}\s*\}\s*\})",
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
    r"\1"
    "\n#endif",
    "mtl_device iOS + A12 enum",
)

# 3b. device.architecture (iOS 17+) 加可用性保护
patch_regex(
    "src/kosmickrisp/bridge/mtl_device.m",
    r"^([ \t]*)(\[device\.architecture\.name\s+getCString:[^\n]+)$",
    r'\1if (@available(iOS 17.0, macOS 14.0, *)) {\n'
    r'\1   \2\n'
    r'\1} else {\n'
    r'\1   snprintf(buffer, 256, "applegpu_ios");\n'
    r'\1}',
    "mtl_device architecture availability",
)

# 3c. peerGroupID / peerIndex (macOS 专属)
patch_regex(
    "src/kosmickrisp/bridge/mtl_device.m",
    r"^([ \t]*)(return\s+device\.peerGroupID;)",
    r"#if TARGET_OS_IPHONE\n\1return 0;\n#else\n\1\2\n#endif",
    "mtl_device peerGroupID",
)
patch_regex(
    "src/kosmickrisp/bridge/mtl_device.m",
    r"^([ \t]*)(return\s+device\.peerIndex;)",
    r"#if TARGET_OS_IPHONE\n\1return 0;\n#else\n\1\2\n#endif",
    "mtl_device peerIndex",
)

# 4. src/kosmickrisp/bridge/mtl_library.m: mathMode / mathFloatingPointFunctions (iOS 18+) 兼容保护
patch_regex(
    "src/kosmickrisp/bridge/mtl_library.m",
    r"^([ \t]*)(comp_opts\.mathMode\s*=\s*MTLMathModeSafe;\n[ \t]*comp_opts\.mathFloatingPointFunctions\s*=\s*MTLMathFloatingPointFunctionsPrecise;)",
    r"\1if (@available(iOS 18.0, macOS 15.0, *)) {\n"
    r"\1   comp_opts.mathMode = MTLMathModeSafe;\n"
    r"\1   comp_opts.mathFloatingPointFunctions = MTLMathFloatingPointFunctionsPrecise;\n"
    r"\1} else {\n"
    r"\1   comp_opts.fastMathEnabled = NO;\n"
    r"\1}",
    "mtl_library mathMode availability",
)

# 5. 临时诊断：打印 kk_physical_device.c 中的设备过滤/初始化代码
phys_c = mesa_dir / "src/kosmickrisp/vulkan/kk_physical_device.c"
lines = phys_c.read_text(encoding="utf-8").splitlines()
print("=== kk_physical_device.c device filter lines ===")
printed = set()
for i, line in enumerate(lines, 1):
    if any(k in line for k in ("try_create", "enumerate", "mtl_device", "arch", "apple", "INCOMPATIBLE", "family", "tier", "Tier")):
        start = max(0, i - 2)
        end = min(len(lines), i + 12)
        print(f"--- L{start+1}-L{end} ---")
        for j in range(start, end):
            if j not in printed:
                print(f"{j+1}: {lines[j]}")
                printed.add(j)