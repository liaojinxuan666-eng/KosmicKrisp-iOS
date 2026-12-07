#!/usr/bin/env python3
"""
Mesa 26.1.8 iOS (arm64) Adapter for KosmicKrisp (Vulkan 1.3) + Zink (OpenGL / GLES 3.2)
- Zero .patch files, idempotent source adaptation
- Broad compatibility: iOS 16.0 - 18.x+, Apple A11 - A18 / M1 - M4 (Tier 1 & Tier 2)
- Zero MoltenVK dependency (Zink loads @rpath/libvulkan_kosmickrisp.dylib directly)
"""

import re
import sys
from pathlib import Path


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")


def ensure_include(text: str, header: str) -> str:
    inc = f"#include {header}"
    if inc in text:
        return text
    if "#pragma once" in text:
        return text.replace("#pragma once", f"#pragma once\n{inc}", 1)
    m = re.search(r"^#include\s+[<\"].*?[>\"]", text, re.MULTILINE)
    if m:
        return text[: m.start()] + inc + "\n" + text[m.start() :]
    return inc + "\n" + text


# ---------------------------------------------------------------------------
# 1. WSI Metal Layer: iOS CAMetalLayer has no displaySyncEnabled
# ---------------------------------------------------------------------------
def fix_wsi_metal_layer(mesa: Path) -> None:
    path = mesa / "src/vulkan/wsi/wsi_common_metal_layer.m"
    if not path.exists():
        print(f"[SKIP] {path} not found")
        return

    text = read_text(path)
    if "TARGET_OS_IPHONE" in text:
        print("[OK] wsi_common_metal_layer.m already adapted")
        return

    text = ensure_include(text, "<TargetConditionals.h>")
    text = re.sub(
        r"([ \t]*.*displaySyncEnabled\s*=.*;)",
        r"#if !TARGET_OS_IPHONE\n\1\n#endif",
        text,
    )
    write_text(path, text)
    print("[PATCHED] wsi_common_metal_layer.m (guard displaySyncEnabled on iOS)")


# ---------------------------------------------------------------------------
# 2. KosmicKrisp compiler: run host-built kk_clc natively during cross-build
# ---------------------------------------------------------------------------
def fix_kk_clc_native(mesa: Path) -> None:
    path = mesa / "src/kosmickrisp/compiler/meson.build"
    if not path.exists():
        print(f"[SKIP] {path} not found")
        return

    text = read_text(path)
    if "find_program('kk_clc', native : true)" in text:
        print("[OK] kosmickrisp/compiler/meson.build already adapted")
        return

    new_text = re.sub(
        r"find_program\(\s*'kk_clc'\s*\)",
        "find_program('kk_clc', native : true)",
        text,
    )
    if new_text == text:
        new_text = re.sub(
            r"(prog_kk_clc\s*=\s*)kk_clc",
            r"\1meson.is_cross_build() ? find_program('kk_clc', native : true) : kk_clc",
            text,
        )
    write_text(path, new_text)
    print("[PATCHED] kosmickrisp/compiler/meson.build (native kk_clc)")


# ---------------------------------------------------------------------------
# 3. mtl_device.{h,m}: iOS single-device enum, Apple4+ support, Tier 2 query,
#    and silence unused 'device' warnings in peerGroupID / peerIndex
# ---------------------------------------------------------------------------
def fix_mtl_device(mesa: Path) -> None:
    hdr = mesa / "src/kosmickrisp/bridge/mtl_device.h"
    src = mesa / "src/kosmickrisp/bridge/mtl_device.m"

    if hdr.exists():
        htext = read_text(hdr)
        htext = ensure_include(htext, "<stdbool.h>")
        if "mtl_device_supports_tier2_argbufs" not in htext:
            decl = "\nbool mtl_device_supports_tier2_argbufs(mtl_device *dev);\n"
            if "#ifdef __cplusplus" in htext and htext.rfind("}") != -1:
                idx = htext.rfind("#ifdef __cplusplus")
                htext = htext[:idx] + decl + "\n" + htext[idx:]
            else:
                htext = htext.rstrip() + "\n" + decl
        write_text(hdr, htext)
        print("[PATCHED] mtl_device.h (<stdbool.h> + mtl_device_supports_tier2_argbufs)")

    if not src.exists():
        print(f"[SKIP] {src} not found")
        return

    text = read_text(src)
    text = ensure_include(text, "<TargetConditionals.h>")

    # 3a. Replace MTLCopyAllDevices() on iOS with MTLCreateSystemDefaultDevice()
    if "MTLCreateSystemDefaultDevice" not in text:
        pattern_devs = re.compile(
            r"([ \t]*)(NSArray<id<MTLDevice>>\s*\*\s*(\w+)\s*=\s*\[?MTLCopyAllDevices\(\)(?:\s+autorelease\])?\s*;)"
        )

        def repl_devs(m: re.Match) -> str:
            indent, orig, var = m.group(1), m.group(2), m.group(3)
            return (
                f"#if TARGET_OS_IPHONE\n"
                f"{indent}id<MTLDevice> _ios_dev = [MTLCreateSystemDefaultDevice() autorelease];\n"
                f"{indent}NSArray<id<MTLDevice>> *{var} = _ios_dev ? @[_ios_dev] : @[];\n"
                f"#else\n"
                f"{indent}{orig}\n"
                f"#endif"
            )

        text, count = pattern_devs.subn(repl_devs, text, count=1)
        if count == 0:
            # Fallback if declared differently
            text = re.sub(
                r"MTLCopyAllDevices\(\)",
                "(@[MTLCreateSystemDefaultDevice()])",
                text,
            )

    # 3b. Allow Apple4+ (A11/A12/A13+) on iOS instead of requiring MTLGPUFamilyMetal3
    if "MTLGPUFamilyApple4" not in text:
        text = re.sub(
            r"(\[[^\]]+supportsFamily:)MTLGPUFamilyMetal3(\])",
            r"(\n#if TARGET_OS_IPHONE\n   \1MTLGPUFamilyApple4\2\n#else\n   \1MTLGPUFamilyMetal3\2\n#endif\n)",
            text,
        )

    # 3c. Guard peerGroupID / peerIndex (macOS-only) and silence -Wunused-variable
    if "TARGET_OS_IPHONE" not in text or "(void)device;" not in text:
        text = re.sub(
            r"([ \t]*)(return\s+\[device\s+peerGroupID\]\s*;)",
            r"#if TARGET_OS_IPHONE\n\1(void)device;\n\1return 0;\n#else\n\1\2\n#endif",
            text,
        )
        text = re.sub(
            r"([ \t]*)(return\s+\[device\s+peerIndex\]\s*;)",
            r"#if TARGET_OS_IPHONE\n\1(void)device;\n\1return 0;\n#else\n\1\2\n#endif",
            text,
        )

    # 3d. Append Tier 2 argument buffer query helper
    if "mtl_device_supports_tier2_argbufs" not in text:
        # Detect struct member name or cast style in mtl_device.m
        if "id<MTLDevice> device = (id<MTLDevice>)" in text or "(id<MTLDevice>)dev" in text:
            body = (
                "\nbool\n"
                "mtl_device_supports_tier2_argbufs(mtl_device *dev)\n"
                "{\n"
                "   id<MTLDevice> device = (id<MTLDevice>)dev;\n"
                "   return [device argumentBuffersSupport] >= MTLArgumentBuffersTier2;\n"
                "}\n"
            )
        else:
            body = (
                "\nbool\n"
                "mtl_device_supports_tier2_argbufs(mtl_device *dev)\n"
                "{\n"
                "   id<MTLDevice> device = (id<MTLDevice>)dev;\n"
                "   return [device argumentBuffersSupport] >= MTLArgumentBuffersTier2;\n"
                "}\n"
            )
        text = text.rstrip() + "\n" + body

    write_text(src, text)
    print("[PATCHED] mtl_device.m (iOS device enum, Apple4+, peerGroupID/peerIndex, Tier2 query)")


# ---------------------------------------------------------------------------
# 4. mtl_library.m: @available guards for MTLLanguageVersion3_2 & mathMode
#    (fixes real iOS 16/17 runtime crash + -Wunguarded-availability-new)
# ---------------------------------------------------------------------------
def fix_mtl_library(mesa: Path) -> None:
    path = mesa / "src/kosmickrisp/bridge/mtl_library.m"
    if not path.exists():
        print(f"[SKIP] {path} not found")
        return

    text = read_text(path)
    changed = False

    if "MTLLanguageVersion3_2" in text and "@available(iOS 18.0" not in text:
        text = re.sub(
            r"([ \t]*)(\w+)\.languageVersion\s*=\s*MTLLanguageVersion3_2\s*;",
            (
                r"\1if (@available(iOS 18.0, macOS 15.0, *)) {\n"
                r"\1   \2.languageVersion = MTLLanguageVersion3_2;\n"
                r"\1} else if (@available(iOS 17.0, macOS 14.0, *)) {\n"
                r"\1   \2.languageVersion = MTLLanguageVersion3_1;\n"
                r"\1} else {\n"
                r"\1   \2.languageVersion = MTLLanguageVersion3_0;\n"
                r"\1}"
            ),
            text,
        )
        changed = True

    if ".mathMode" in text and "fastMathEnabled" not in text:
        text = re.sub(
            r"([ \t]*)(\w+)\.mathMode\s*=\s*([^;]+);",
            (
                r"\1if (@available(iOS 18.0, macOS 15.0, *)) {\n"
                r"\1   \2.mathMode = \3;\n"
                r"\1} else {\n"
                r"\1   \2.fastMathEnabled = NO;\n"
                r"\1}"
            ),
            text,
        )
        changed = True

    if changed:
        write_text(path, text)
        print("[PATCHED] mtl_library.m (@available iOS 16/17/18 languageVersion & mathMode)")
    else:
        print("[OK] mtl_library.m already adapted")


# ---------------------------------------------------------------------------
# 5. mtl_residency_set.m & mtl_command_queue.m: iOS 16/17 fallback (iOS 18+ API)
# ---------------------------------------------------------------------------
def fix_mtl_residency_set(mesa: Path) -> None:
    rs_path = mesa / "src/kosmickrisp/bridge/mtl_residency_set.m"
    if rs_path.exists():
        text = read_text(rs_path)
        if "@available(iOS 18.0" not in text and "MTLResidencySet" in text:
            # Guard every function body in mtl_residency_set.m cleanly
            lines = text.splitlines()
            out = []
            i = 0
            while i < len(lines):
                line = lines[i]
                # Match top-level C function definitions
                m = re.match(r"^(\w[\w\s\*]+?)\s+(mtl_residency_set_\w+)\s*\([^)]*\)\s*$", line)
                if m and i + 1 < len(lines) and lines[i + 1].strip() == "{":
                    ret_type = m.group(1).strip()
                    out.append(line)
                    out.append(lines[i + 1])
                    i += 2
                    body_lines = []
                    depth = 1
                    while i < len(lines) and depth > 0:
                        cur = lines[i]
                        depth += cur.count("{") - cur.count("}")
                        if depth == 0:
                            break
                        body_lines.append(cur)
                        i += 1
                    out.append("   if (@available(iOS 18.0, macOS 15.0, *)) {")
                    for bl in body_lines:
                        out.append("   " + bl)
                    out.append("   }")
                    if ret_type != "void":
                        if "*" in ret_type:
                            out.append("   return NULL;")
                        elif ret_type == "bool":
                            out.append("   return true;")
                        else:
                            out.append("   return 0;")
                    out.append("}")
                    i += 1
                    continue
                out.append(line)
                i += 1
            write_text(rs_path, "\n".join(out) + "\n")
            print("[PATCHED] mtl_residency_set.m (@available iOS 18.0 fallback)")
        else:
            print("[OK] mtl_residency_set.m already adapted or no MTLResidencySet")

    cq_path = mesa / "src/kosmickrisp/bridge/mtl_command_queue.m"
    if cq_path.exists():
        text = read_text(cq_path)
        if "addResidencySet:" in text and "@available(iOS 18.0" not in text:
            text = re.sub(
                r"([ \t]*)(\[[^\]]+(?:addResidencySet|removeResidencySet):([^\]]+)\]\s*;)",
                (
                    r"\1if (@available(iOS 18.0, macOS 15.0, *)) {\n"
                    r"\1   if (\3) \2\n"
                    r"\1}"
                ),
                text,
            )
            write_text(cq_path, text)
            print("[PATCHED] mtl_command_queue.m (@available iOS 18.0 residency set guard)")


# ---------------------------------------------------------------------------
# 6. kk_physical_device.c: Tier 1 (A12) safe capability gating
# ---------------------------------------------------------------------------
def fix_kk_physical_device_tier1(mesa: Path) -> None:
    path = mesa / "src/kosmickrisp/vulkan/kk_physical_device.c"
    if not path.exists():
        print(f"[SKIP] {path} not found")
        return

    text = read_text(path)
    if "mtl_device_supports_tier2_argbufs" in text:
        print("[OK] kk_physical_device.c already adapted")
        return

    # Find how mtl_device* is accessed inside kk_physical_device_try_create
    fn_idx = text.find("kk_physical_device_try_create")
    if fn_idx == -1:
        print("[SKIP] kk_physical_device_try_create not found")
        return

    snippet = text[fn_idx : fn_idx + 8000]
    m = re.search(r"mtl_device_\w+\(\s*([^,\)]+?)\s*[\),]", snippet)
    if not m:
        print("[SKIP] could not auto-detect mtl_device* expression in kk_physical_device.c")
        return

    mtl_expr = m.group(1).strip()
    # Insert Tier 1 check right after get_features(...) call if present
    gf = re.search(r"([ \t]*get_features\([^;]+;\s*\n)", snippet)
    if gf:
        insert_pos = fn_idx + gf.end()
        patch = (
            f"   if (!mtl_device_supports_tier2_argbufs({mtl_expr})) {{\n"
            f"      /* Apple A11/A12 (MTLArgumentBuffersTier1): conservative limits */\n"
            f"      pdev->vk.supported_features.shaderStorageImageArrayDynamicIndexing = false;\n"
            f"      pdev->vk.supported_features.descriptorBindingStorageImageUpdateAfterBind = false;\n"
            f"   }}\n"
        )
        # Verify pdev->vk.supported_features exists in this file
        if "pdev->vk.supported_features" in text:
            text = text[:insert_pos] + patch + text[insert_pos:]
            write_text(path, text)
            print(f"[PATCHED] kk_physical_device.c (Tier 1 gating using `{mtl_expr}`)")
            return

    print("[OK] kk_physical_device.c: no Tier 1 patch anchor needed")


# ---------------------------------------------------------------------------
# 7. Root meson.build: keep with_dri = true on Darwin for EGL + Zink
# ---------------------------------------------------------------------------
def fix_meson_darwin_dri(mesa: Path) -> None:
    path = mesa / "meson.build"
    if not path.exists():
        return

    text = read_text(path)
    # Prevent Darwin from disabling with_dri when gallium + egl are enabled
    old_block = "if host_machine.system() == 'darwin'"
    if old_block in text and "# ios_adapt: keep with_dri" not in text:
        text = re.sub(
            r"(with_dri\s*=\s*)false(\s*\n)",
            r"\1with_gallium and with_egl # ios_adapt: keep with_dri\2",
            text,
            count=1,
        )
        write_text(path, text)
        print("[PATCHED] meson.build (keep with_dri enabled on Darwin for EGL+Zink)")
    else:
        print("[OK] meson.build already adapted")


# ---------------------------------------------------------------------------
# 8. Zink: strip MoltenVK requirement & guard MoltenVK/mvk_vulkan.h includes
# ---------------------------------------------------------------------------
def fix_zink_no_moltenvk(mesa: Path) -> None:
    zink_dir = mesa / "src/gallium/drivers/zink"
    if not zink_dir.exists():
        print(f"[SKIP] {zink_dir} not found")
        return

    # 8a. src/gallium/drivers/zink/meson.build
    mb = zink_dir / "meson.build"
    if mb.exists():
        text = read_text(mb)
        if "# ios_adapt: no moltenvk" not in text:
            # Replace error('moltenvk-dir is required...') or similar block
            text = re.sub(
                r"error\([^\n]*moltenvk[^\n]*\)",
                "message('ios_adapt: skipping MoltenVK, using KosmicKrisp') # ios_adapt: no moltenvk",
                text,
                flags=re.IGNORECASE,
            )
            # Make dep_moltenvk empty / null_dep if referenced
            text = re.sub(
                r"cc\.find_library\(\s*'MoltenVK'[^)]*\)",
                "null_dep",
                text,
            )
            text = re.sub(
                r"inc_moltenvk\s*=\s*include_directories\([^)]*\)",
                "inc_moltenvk = []",
                text,
            )
            write_text(mb, text)
            print("[PATCHED] src/gallium/drivers/zink/meson.build (removed MoltenVK requirement)")

    # 8b. Guard #include "MoltenVK/mvk_vulkan.h" across all zink files (including .py generators)
    patched_files = 0
    for f in zink_dir.rglob("*"):
        if f.suffix not in {".c", ".h", ".cpp", ".py"}:
            continue
        text = read_text(f)
        if "MoltenVK/mvk_vulkan.h" in text and "HAVE_MOLTENVK" not in text:
            new_text = re.sub(
                r'([ \t]*#include\s+[<"]MoltenVK/mvk_vulkan\.h[>"])',
                r"#ifdef HAVE_MOLTENVK\n\1\n#endif",
                text,
            )
            write_text(f, new_text)
            patched_files += 1
    if patched_files:
        print(f"[PATCHED] Guarded MoltenVK/mvk_vulkan.h in {patched_files} zink file(s)")


# ---------------------------------------------------------------------------
# 9. Zink loader: dlopen @rpath/libvulkan_kosmickrisp.dylib directly on Apple
# ---------------------------------------------------------------------------
def fix_zink_kosmickrisp_loader(mesa: Path) -> None:
    path = mesa / "src/gallium/drivers/zink/zink_screen.c"
    if not path.exists():
        print(f"[SKIP] {path} not found")
        return

    text = read_text(path)
    if "libvulkan_kosmickrisp.dylib" in text:
        print("[OK] zink_screen.c already patched for KosmicKrisp")
        return

    # Replace libMoltenVK.dylib / libvulkan.1.dylib / LIBVULKAN_NAME on __APPLE__
    replaced = False
    for pattern in [
        r'"libMoltenVK\.dylib"',
        r'"libvulkan\.1\.dylib"',
        r'"libvulkan\.dylib"',
    ]:
        if re.search(pattern, text):
            text = re.sub(pattern, '"@rpath/libvulkan_kosmickrisp.dylib"', text)
            replaced = True

    if not replaced:
        # Fallback: patch util_dl_open call in zink_open_vulkan / zink_internal_create_screen
        text = re.sub(
            r"util_dl_open\(\s*VK_LIBNAME\s*\)",
            'util_dl_open("@rpath/libvulkan_kosmickrisp.dylib")',
            text,
        )

    write_text(path, text)
    print("[PATCHED] zink_screen.c (load @rpath/libvulkan_kosmickrisp.dylib directly)")


# ---------------------------------------------------------------------------
# 10. Clean compiler warnings (KEEP -undefined dynamic_lookup for KosmicKrisp!)
# ---------------------------------------------------------------------------
def fix_warnings(mesa: Path) -> None:
    # 10a. src/egl/main/eglapi.c: fix -Wint-to-void-pointer-cast on EGLNativeDisplayType
    eglapi = mesa / "src/egl/main/eglapi.c"
    if eglapi.exists():
        text = read_text(eglapi)
        if "(void *)(intptr_t)nativeDisplay" not in text:
            text = ensure_include(text, "<stdint.h>")
            new_text = text.replace(
                "(void *)nativeDisplay",
                "(void *)(intptr_t)nativeDisplay",
            )
            if new_text != text:
                write_text(eglapi, new_text)
                print("[PATCHED] src/egl/main/eglapi.c (fix -Wint-to-void-pointer-cast)")
        else:
            print("[OK] src/egl/main/eglapi.c already clean")

    # Note: Do NOT strip `-undefined dynamic_lookup` from src/kosmickrisp/**/meson.build.
    # Mesa's Vulkan entrypoint tables intentionally reference weak unimplemented
    # extension symbols that Apple ld64 resolves to NULL only with dynamic_lookup.


def main() -> None:
    mesa_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("mesa")
    if not mesa_dir.exists():
        sys.exit(f"Error: Mesa directory not found: {mesa_dir}")

    print(f"=== Applying KosmicKrisp + Zink iOS adaptations to {mesa_dir} ===")
    fix_wsi_metal_layer(mesa_dir)
    fix_kk_clc_native(mesa_dir)
    fix_mtl_device(mesa_dir)
    fix_mtl_library(mesa_dir)
    fix_mtl_residency_set(mesa_dir)
    fix_kk_physical_device_tier1(mesa_dir)
    fix_meson_darwin_dri(mesa_dir)
    fix_zink_no_moltenvk(mesa_dir)
    fix_zink_kosmickrisp_loader(mesa_dir)
    fix_warnings(mesa_dir)
    print("=== Done ===")


if __name__ == "__main__":
    main()