#!/usr/bin/env python3
from pathlib import Path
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