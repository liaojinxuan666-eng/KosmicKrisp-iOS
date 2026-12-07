#!/usr/bin/env python3
"""
iOS (arm64) source adapter for KosmicKrisp (Vulkan) and Zink (OpenGL ES / EGL), Mesa 26.1.8.

- No .patch files: every change is an exact-text or small-regex edit of the Mesa tree.
- Fail fast: a required patch that cannot find its anchor stops the script with exit code 1,
  so a wrong anchor shows up in this one-second step and not two minutes into the compile.
- Honest reporting: "[ok]" means the file changed, "[already]" means it was patched before.
- Verified on a real device: Apple A12 GPU (MTLGPUFamilyApple5).

Usage: python3 scripts/ios_adapt.py <mesa_source_dir>
"""

import re
import sys
from pathlib import Path

FAILED = []


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")


def ok(label: str, extra: str = "") -> None:
    print(f"[ok] {label}" + (f" ({extra})" if extra else ""))


def already(label: str) -> None:
    print(f"[already] {label}")


def fail(label: str, why: str) -> None:
    FAILED.append(label)
    print(f"[FAIL] {label}: {why}")


def patch_text(path: Path, label: str, old: str, new: str, *, required: bool = True) -> bool:
    """Replace one exact piece of text. `old` must occur exactly once."""
    if not path.exists():
        if required:
            fail(label, f"{path} not found")
        else:
            print(f"[skip] {label}: {path} not found")
        return False
    text = read_text(path)
    if new in text:
        already(label)
        return True
    count = text.count(old)
    if count != 1:
        why = f"anchor found {count} times in {path.name}, expected 1"
        if required:
            fail(label, why)
        else:
            print(f"[skip] {label}: {why}")
        return False
    write_text(path, text.replace(old, new, 1))
    ok(label)
    return True


def add_include(path: Path, header: str) -> None:
    """Put `#include <header>` at the top of a file if it is not there yet."""
    inc = f"#include {header}"
    text = read_text(path)
    if inc not in text:
        write_text(path, inc + "\n" + text)


# ---------------------------------------------------------------------------
# 1. WSI: iOS CAMetalLayer has no displaySyncEnabled
# ---------------------------------------------------------------------------
def fix_wsi_metal_layer(mesa: Path) -> None:
    path = mesa / "src/vulkan/wsi/wsi_common_metal_layer.m"
    done = patch_text(
        path,
        "wsi_common_metal_layer.m: guard displaySyncEnabled",
        "      metal_layer.displaySyncEnabled = !enable_immediate;\n",
        "#if !TARGET_OS_IPHONE\n"
        "      metal_layer.displaySyncEnabled = !enable_immediate;\n"
        "#endif\n",
    )
    if done:
        add_include(path, "<TargetConditionals.h>")


# ---------------------------------------------------------------------------
# 2. KosmicKrisp: use the host-built kk_clc while cross-compiling
#    kk_clc is defined in src/kosmickrisp/clc/meson.build. Built inside the iOS tree it is an iOS
#    binary, which macOS kills (SIGKILL, ninja "code=137") when libkk_shaders tries to run it.
# ---------------------------------------------------------------------------
def fix_kk_clc_native(mesa: Path) -> None:
    label = "kosmickrisp/clc/meson.build: use native kk_clc"
    path = mesa / "src/kosmickrisp/clc/meson.build"
    if not path.exists():
        fail(label, f"{path} not found")
        return
    text = read_text(path)
    if "find_program('kk_clc'" in text:
        already(label)
        return
    m = re.search(r"^prog_kk_clc\s*=\s*executable\s*\(", text, re.M)
    if not m:
        fail(label, "prog_kk_clc = executable( not found")
        return
    depth, i, end = 0, m.end() - 1, -1
    while i < len(text):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
        i += 1
    if end < 0:
        fail(label, "unbalanced parentheses in executable(...)")
        return
    block = text[m.start():end]
    indented = "\n".join(("  " + ln) if ln.strip() else ln for ln in block.splitlines())
    wrapped = (
        "if get_option('precomp-compiler') == 'system'\n"
        "  prog_kk_clc = find_program('kk_clc', native : true)\n"
        "else\n"
        f"{indented}\n"
        "endif"
    )
    write_text(path, text[:m.start()] + wrapped + text[end:])
    ok(label)


# ---------------------------------------------------------------------------
# 3. mtl_device.{h,m}: iOS device enumeration, A12 family, iOS 17 API, macOS-only peer properties
# ---------------------------------------------------------------------------
def fix_mtl_device(mesa: Path) -> None:
    src = mesa / "src/kosmickrisp/bridge/mtl_device.m"
    hdr = mesa / "src/kosmickrisp/bridge/mtl_device.h"
    name = "mtl_device.m"

    # 3a. oldest GPU family: Metal3 on macOS, Apple5 (A12) on iOS
    patch_text(
        src,
        f"{name}: GPU family macro",
        "#include <Metal/MTLCaptureManager.h>\n",
        "#include <Metal/MTLCaptureManager.h>\n"
        "#include <TargetConditionals.h>\n"
        "\n"
        "/* ios_adapt: A12 (MTLGPUFamilyApple5) is the oldest GPU family verified on iOS */\n"
        "#if TARGET_OS_IPHONE\n"
        "#define KK_MIN_GPU_FAMILY MTLGPUFamilyApple5\n"
        "#else\n"
        "#define KK_MIN_GPU_FAMILY MTLGPUFamilyMetal3\n"
        "#endif\n",
    )
    patch_text(
        src,
        f"{name}: use KK_MIN_GPU_FAMILY",
        "[devs[i] supportsFamily:MTLGPUFamilyMetal3]",
        "[devs[i] supportsFamily:KK_MIN_GPU_FAMILY]",
    )

    # 3b. MTLCopyAllDevices() is macOS only
    patch_text(
        src,
        f"{name}: iOS device enumeration",
        "      NSArray<id<MTLDevice>> *devs = [MTLCopyAllDevices() autorelease];\n",
        "#if TARGET_OS_IPHONE\n"
        "      id<MTLDevice> ios_dev = [MTLCreateSystemDefaultDevice() autorelease];\n"
        "      NSArray<id<MTLDevice>> *devs = ios_dev ? @[ios_dev] : @[];\n"
        "#else\n"
        "      NSArray<id<MTLDevice>> *devs = [MTLCopyAllDevices() autorelease];\n"
        "#endif\n",
    )

    # 3c. device.architecture needs iOS 17
    patch_text(
        src,
        f"{name}: guard device.architecture (iOS 17)",
        "      [device.architecture.name getCString:buffer maxLength:(sizeof(char) * 256) encoding:NSUTF8StringEncoding];\n",
        "      if (@available(iOS 17.0, macOS 14.0, *)) {\n"
        "         [device.architecture.name getCString:buffer maxLength:(sizeof(char) * 256) encoding:NSUTF8StringEncoding];\n"
        "      } else {\n"
        "         snprintf(buffer, 256, \"applegpu_ios\");\n"
        "      }\n",
    )

    # 3d. peerGroupID / peerIndex exist on macOS only
    for prop in ("peerGroupID", "peerIndex"):
        patch_text(
            src,
            f"{name}: {prop} is macOS only",
            f"      return device.{prop};\n",
            "#if TARGET_OS_IPHONE\n"
            "      (void)device;\n"
            "      return 0;\n"
            "#else\n"
            f"      return device.{prop};\n"
            "#endif\n",
        )

    # 3e. Tier 2 argument buffer query (not called yet)
    if src.exists() and "mtl_device_supports_tier2_argbufs" not in read_text(src):
        write_text(
            src,
            read_text(src).rstrip()
            + "\n\nbool\n"
            "mtl_device_supports_tier2_argbufs(mtl_device *dev)\n"
            "{\n"
            "   id<MTLDevice> device = (id<MTLDevice>)dev;\n"
            "   return [device argumentBuffersSupport] >= MTLArgumentBuffersTier2;\n"
            "}\n",
        )
        ok(f"{name}: mtl_device_supports_tier2_argbufs()")
    if hdr.exists() and "mtl_device_supports_tier2_argbufs" not in read_text(hdr):
        htext = read_text(hdr)
        if "<stdbool.h>" not in htext:
            htext = "#include <stdbool.h>\n" + htext
        write_text(hdr, htext.rstrip() + "\n\nbool mtl_device_supports_tier2_argbufs(mtl_device *dev);\n")
        ok("mtl_device.h: declare mtl_device_supports_tier2_argbufs()")


# ---------------------------------------------------------------------------
# 4. mtl_library.m: MSL 3.2, mathMode and mathFloatingPointFunctions need iOS 18
# ---------------------------------------------------------------------------
def fix_mtl_library(mesa: Path) -> None:
    patch_text(
        mesa / "src/kosmickrisp/bridge/mtl_library.m",
        "mtl_library.m: guard iOS 18 compile options",
        "      comp_opts.languageVersion = MTLLanguageVersion3_2;\n"
        "      comp_opts.mathMode = MTLMathModeSafe;\n"
        "      comp_opts.mathFloatingPointFunctions = MTLMathFloatingPointFunctionsPrecise;\n",
        "      if (@available(iOS 18.0, macOS 15.0, *)) {\n"
        "         comp_opts.languageVersion = MTLLanguageVersion3_2;\n"
        "         comp_opts.mathMode = MTLMathModeSafe;\n"
        "         comp_opts.mathFloatingPointFunctions = MTLMathFloatingPointFunctionsPrecise;\n"
        "      } else if (@available(iOS 17.0, macOS 14.0, *)) {\n"
        "         comp_opts.languageVersion = MTLLanguageVersion3_1;\n"
        "         comp_opts.fastMathEnabled = NO;\n"
        "      } else {\n"
        "         comp_opts.languageVersion = MTLLanguageVersion3_0;\n"
        "         comp_opts.fastMathEnabled = NO;\n"
        "      }\n",
    )


# ---------------------------------------------------------------------------
# 5. mtl_residency_set.m: MTLResidencySet is iOS 18+
#    Below iOS 18 mtl_new_residency_set() returns NULL, so device creation fails cleanly
#    instead of crashing on an unrecognized selector.
# ---------------------------------------------------------------------------
RESIDENCY_FUNC = re.compile(
    r"^(?P<head>(?P<ret>mtl_residency_set \*|void)\n(?P<name>mtl_\w+)\((?P<args>[^)]*)\)\n\{\n)"
    r"(?P<body>.*?)^\}$",
    re.M | re.S,
)


def fix_mtl_residency_set(mesa: Path) -> None:
    label = "mtl_residency_set.m: guard iOS 18 API"
    path = mesa / "src/kosmickrisp/bridge/mtl_residency_set.m"
    if not path.exists():
        fail(label, f"{path} not found")
        return
    text = read_text(path)
    if "@available(iOS 18.0" in text:
        already(label)
        return

    def wrap(m: re.Match) -> str:
        body = "".join(("   " + ln) if ln.strip() else ln for ln in m.group("body").splitlines(keepends=True))
        fallback = "   return NULL;\n" if m.group("ret").endswith("*") else ""
        return (
            m.group("head")
            + "   if (@available(iOS 18.0, macOS 15.0, *)) {\n"
            + body
            + "   }\n"
            + fallback
            + "}"
        )

    new_text, count = RESIDENCY_FUNC.subn(wrap, text)
    if count == 0:
        fail(label, "no residency set function matched")
        return
    write_text(path, new_text)
    ok(label, f"{count} functions")


# ---------------------------------------------------------------------------
# 6. Optional: Tier 1 argument buffer gating in kk_physical_device.c (A11/A12)
#    Not applied by the current Mesa layout. Reported, never fatal.
# ---------------------------------------------------------------------------
def fix_kk_physical_device_tier1(mesa: Path) -> None:
    path = mesa / "src/kosmickrisp/vulkan/kk_physical_device.c"
    if path.exists() and "kk_physical_device_try_create" in read_text(path):
        print("[NOT APPLIED] kk_physical_device.c Tier 1 gating: anchor exists, patch not implemented")
    else:
        print("[NOT APPLIED] kk_physical_device.c Tier 1 gating: no kk_physical_device_try_create in 26.1.8")


# ---------------------------------------------------------------------------
# 7. Root meson.build: keep with_dri on Darwin for EGL + Zink
# ---------------------------------------------------------------------------
def fix_meson_darwin_dri(mesa: Path) -> None:
    patch_text(
        mesa / "meson.build",
        "meson.build: with_dri = with_gallium",
        "with_dri = false\n",
        "with_dri = with_gallium # ios_adapt: keep with_dri\n",
    )


# ---------------------------------------------------------------------------
# 8. Zink without MoltenVK
#    All MoltenVK specific code in Zink sits under #if defined(MVK_VERSION), and MVK_VERSION comes
#    from MoltenVK/mvk_config.h. Guarding every MoltenVK include compiles that code out.
#    The includes live in .c, .h and also in the zink_instance.py generator template.
# ---------------------------------------------------------------------------
MVK_INCLUDE = re.compile(r'^[ \t]*#[ \t]*include[ \t]+[<"]MoltenVK/[^>"]+[>"]')


def fix_zink_no_moltenvk(mesa: Path) -> None:
    zink = mesa / "src/gallium/drivers/zink"
    if not zink.exists():
        fail("zink: no MoltenVK", f"{zink} not found")
        return

    mb = zink / "meson.build"
    text = read_text(mb)
    new_text = re.sub(
        r"^([ \t]*)error\([^\n]*moltenvk[^\n]*\)[ \t]*$",
        r"\1message('ios_adapt: skipping MoltenVK, using KosmicKrisp') # ios_adapt: no moltenvk",
        text,
        flags=re.M | re.I,
    )
    if new_text != text:
        write_text(mb, new_text)
        ok("zink/meson.build: no MoltenVK error")
    elif "ios_adapt: no moltenvk" in text:
        already("zink/meson.build: no MoltenVK error")
    else:
        fail("zink/meson.build: no MoltenVK error", "no moltenvk error() found")

    guarded = 0
    for f in sorted(zink.rglob("*")):
        if f.suffix not in {".c", ".h", ".cpp", ".hpp", ".py"}:
            continue
        out, n = [], 0
        for line in read_text(f).splitlines(keepends=True):
            if MVK_INCLUDE.match(line) and not (out and out[-1].strip() == "#ifdef HAVE_MOLTENVK"):
                out += ["#ifdef HAVE_MOLTENVK\n", line, "#endif\n"]
                n += 1
            else:
                out.append(line)
        if n:
            write_text(f, "".join(out))
            guarded += n
    if guarded:
        ok("zink: guard MoltenVK includes", f"{guarded} includes")
    else:
        already("zink: guard MoltenVK includes")

    leftover = [
        str(f.relative_to(mesa))
        for f in zink.rglob("*")
        if f.suffix in {".c", ".h", ".cpp", ".hpp", ".py"}
        and any(MVK_INCLUDE.match(ln) for ln in read_text(f).splitlines())
        and "#ifdef HAVE_MOLTENVK" not in read_text(f)
    ]
    if leftover:
        fail("zink: guard MoltenVK includes", f"unguarded in {leftover}")


# ---------------------------------------------------------------------------
# 9. Zink loads the KosmicKrisp ICD directly (and resolves vk_icdGetInstanceProcAddr)
# ---------------------------------------------------------------------------
def fix_zink_kosmickrisp_loader(mesa: Path) -> None:
    path = mesa / "src/gallium/drivers/zink/zink_screen.c"
    patch_text(
        path,
        "zink_screen.c: load @rpath/libvulkan_kosmickrisp.dylib",
        '#define VK_LIBNAME "libvulkan.1.dylib"',
        '#define VK_LIBNAME "@rpath/libvulkan_kosmickrisp.dylib"',
    )
    label = "zink_screen.c: use vk_icdGetInstanceProcAddr"
    if not path.exists():
        fail(label, f"{path} not found")
        return
    text = read_text(path)
    if "vk_icdGetInstanceProcAddr" in text:
        already(label)
        return
    new_text, n = re.subn(
        r'util_dl_get_proc_address\(([^,]+),\s*"vkGetInstanceProcAddr"\)',
        r'util_dl_get_proc_address(\1, "vk_icdGetInstanceProcAddr")',
        text,
    )
    if n == 0:
        fail(label, 'util_dl_get_proc_address(..., "vkGetInstanceProcAddr") not found')
        return
    write_text(path, new_text)
    ok(label, f"{n} call(s)")


# ---------------------------------------------------------------------------
# 10. Warning cleanup
#     Keep -undefined dynamic_lookup in src/kosmickrisp/**/meson.build: upstream needs it.
# ---------------------------------------------------------------------------
def fix_warnings(mesa: Path) -> None:
    path = mesa / "src/egl/main/eglapi.c"
    if not path.exists():
        print("[skip] eglapi.c not found")
        return
    text = read_text(path)
    if "(void *)(intptr_t)nativeDisplay" in text:
        already("eglapi.c: int-to-void-pointer cast")
    elif "(void *)nativeDisplay" in text:
        text = text.replace("(void *)nativeDisplay", "(void *)(intptr_t)nativeDisplay")
        if "<stdint.h>" not in text:
            text = "#include <stdint.h>\n" + text
        write_text(path, text)
        ok("eglapi.c: int-to-void-pointer cast")
    else:
        print("[skip] eglapi.c: cast not found (only a warning)")


def main() -> None:
    mesa = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("mesa")
    if not mesa.exists():
        sys.exit(f"Error: Mesa directory not found: {mesa}")

    print(f"=== Applying KosmicKrisp + Zink iOS adaptations to {mesa} ===")
    fix_wsi_metal_layer(mesa)
    fix_kk_clc_native(mesa)
    fix_mtl_device(mesa)
    fix_mtl_library(mesa)
    fix_mtl_residency_set(mesa)
    fix_kk_physical_device_tier1(mesa)
    fix_meson_darwin_dri(mesa)
    fix_zink_no_moltenvk(mesa)
    fix_zink_kosmickrisp_loader(mesa)
    fix_warnings(mesa)

    if FAILED:
        print(f"=== {len(FAILED)} required patch(es) failed ===")
        for label in FAILED:
            print(f"  - {label}")
        sys.exit(1)
    print("=== Done ===")


if __name__ == "__main__":
    main()
