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