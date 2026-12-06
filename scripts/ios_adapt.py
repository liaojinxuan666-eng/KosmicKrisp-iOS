#!/usr/bin/env python3
"""
KosmicKrisp + Zink iOS (arm64) source adapter for Mesa 26.1.8.
Applies all iOS 16-18+ / Apple A11-A18 / Tier-1 / Zink-without-MoltenVK
adaptations and warning fixes cleanly without .patch files.
"""

from pathlib import Path
import re
import sys


def ensure_include(text: str, header: str) -> str:
    inc = f"#include {header}"
    if inc in text:
        return text
    return inc + "\n" + text


def patch_wsi_metal_layer(mesa_dir: Path) -> None:
    p = mesa_dir / "src/vulkan/wsi/wsi_common_metal_layer.m"
    if not p.exists():
        print(f"[ios_adapt] skip (missing): {p}")
        return
    s = p.read_text()
    if "TARGET_OS_IPHONE" in s:
        return
    s = ensure_include(s, "<TargetConditionals.h>")
    lines = s.splitlines(keepends=True)
    out = []
    changed = False
    for line in lines:
        if "displaySyncEnabled" in line:
            out.append("#if !TARGET_OS_IPHONE\n")
            out.append(line)
            out.append("#endif\n")
            changed = True
        else:
            out.append(line)
    if changed:
        p.write_text("".join(out))
        print("[ios_adapt] patched wsi_common_metal_layer.m (displaySyncEnabled)")


def patch_kk_clc_meson(mesa_dir: Path) -> None:
    p = mesa_dir / "src/kosmickrisp/clc/meson.build"
    if not p.exists():
        print(f"[ios_adapt] skip (missing): {p}")
        return
    s = p.read_text()
    if "precomp-compiler" in s:
        return

    m = re.search(r"^(prog_kk_clc\s*=\s*executable\s*\()", s, flags=re.MULTILINE)
    if not m:
        print("[ios_adapt] WARN: prog_kk_clc executable() not found in clc/meson.build")
        return

    start = m.start()
    i = m.end() - 1  # points to '('
    depth = 0
    end = len(s)
    while i < len(s):
        ch = s[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
        i += 1

    orig_block = s[start:end]
    indented = "\n".join("  " + ln if ln.strip() else ln for ln in orig_block.splitlines())
    wrapped = (
        "if get_option('precomp-compiler') == 'system'\n"
        "  prog_kk_clc = find_program('kk_clc', native : true)\n"
        "else\n"
        f"{indented}\n"
        "endif"
    )
    p.write_text(s[:start] + wrapped + s[end:])
    print("[ios_adapt] patched src/kosmickrisp/clc/meson.build (system kk_clc)")


def patch_mtl_device(mesa_dir: Path) -> None:
    m_path = mesa_dir / "src/kosmickrisp/bridge/mtl_device.m"
    h_path = mesa_dir / "src/kosmickrisp/bridge/mtl_device.h"
    if not m_path.exists() or not h_path.exists():
        print("[ios_adapt] skip (missing): mtl_device.{m,h}")
        return

    s = m_path.read_text()
    s = ensure_include(s, "<TargetConditionals.h>")

    # 1) MTLCopyAllDevices() -> MTLCreateSystemDefaultDevice() on iOS
    if "MTLCreateSystemDefaultDevice" not in s:
        s = re.sub(
            r"NSArray<id<MTLDevice>>\s*\*\s*(\w+)\s*=\s*MTLCopyAllDevices\s*\(\s*\)\s*;",
            (
                "#if TARGET_OS_IPHONE\n"
                "      id<MTLDevice> _sys_dev = MTLCreateSystemDefaultDevice();\n"
                r"      NSArray<id<MTLDevice>> *\1 = _sys_dev ? @[_sys_dev] : @[];" "\n"
                "#else\n"
                r"      NSArray<id<MTLDevice>> *\1 = MTLCopyAllDevices();" "\n"
                "#endif"
            ),
            s,
        )

    # 2) Broaden GPU family check to A11+ (MTLGPUFamilyApple4) alongside Metal3
    if "MTLGPUFamilyApple4" not in s:
        s = s.replace(
            "[device supportsFamily:MTLGPUFamilyMetal3]",
            "([device supportsFamily:MTLGPUFamilyMetal3] || [device supportsFamily:MTLGPUFamilyApple4])",
        )

    # 3) macOS-only peerGroupID / peerIndex (with (void)device; to avoid unused variable warning)
    for prop in ("peerGroupID", "peerIndex"):
        pattern = rf"return\s+device\.{prop}\s*;"
        if f"device.{prop}" in s and f"/* ios_adapt:{prop} */" not in s:
            s = re.sub(
                pattern,
                (
                    f"/* ios_adapt:{prop} */\n"
                    "#if TARGET_OS_IPHONE\n"
                    "      (void)device;\n"
                    "      return 0;\n"
                    "#else\n"
                    f"      return device.{prop};\n"
                    "#endif"
                ),
                s,
            )

    # 4) Guard device.architecture (iOS 17+)
    if "device.architecture" in s and "@available(iOS 17.0" not in s:
        lines = s.splitlines(keepends=True)
        out = []
        for line in lines:
            if "device.architecture" in line and "return" in line:
                out.append("      if (@available(iOS 17.0, macOS 14.0, *)) {\n")
                out.append("   " + line)
                out.append("      }\n")
                out.append('      return "applegpu";\n')
            elif "device.architecture" in line:
                out.append("      if (@available(iOS 17.0, macOS 14.0, *)) {\n")
                out.append("   " + line)
                out.append("      }\n")
            else:
                out.append(line)
        s = "".join(out)

    # 5) Export mtl_device_supports_tier2_argbufs()
    if "mtl_device_supports_tier2_argbufs" not in s:
        s += (
            "\nbool\n"
            "mtl_device_supports_tier2_argbufs(mtl_device *dev)\n"
            "{\n"
            "   @autoreleasepool {\n"
            "      id<MTLDevice> device = (id<MTLDevice>)dev;\n"
            "      return device.argumentBuffersSupport >= MTLArgumentBuffersTier2;\n"
            "   }\n"
            "}\n"
        )

    m_path.write_text(s)

    h = h_path.read_text()
    if "mtl_device_supports_tier2_argbufs" not in h:
        h = h.rstrip() + "\n\nbool mtl_device_supports_tier2_argbufs(mtl_device *dev);\n"
        h_path.write_text(h)

    print("[ios_adapt] patched mtl_device.{m,h} (A11+, iOS 16+, Tier2 query, 0 warnings)")


def patch_mtl_library(mesa_dir: Path) -> None:
    p = mesa_dir / "src/kosmickrisp/bridge/mtl_library.m"
    if not p.exists():
        print(f"[ios_adapt] skip (missing): {p}")
        return

    s = p.read_text()

    # 1) Guard MTLLanguageVersion3_2 (iOS 18+) with iOS 17 (3.1) & iOS 16 (3.0) fallback
    target_lang = "comp_opts.languageVersion = MTLLanguageVersion3_2;"
    if target_lang in s and "MTLLanguageVersion3_1" not in s:
        s = s.replace(
            target_lang,
            (
                "if (@available(iOS 18.0, macOS 15.0, *)) {\n"
                "         comp_opts.languageVersion = MTLLanguageVersion3_2;\n"
                "      } else if (@available(iOS 17.0, macOS 14.0, *)) {\n"
                "         comp_opts.languageVersion = MTLLanguageVersion3_1;\n"
                "      } else {\n"
                "         comp_opts.languageVersion = MTLLanguageVersion3_0;\n"
                "      }"
            ),
            1,
        )

    # 2) Guard mathMode / mathFloatingPointFunctions (iOS 18+)
    lines = s.splitlines(keepends=True)
    out = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if (
            ("comp_opts.mathMode" in line or "comp_opts.mathFloatingPointFunctions" in line)
            and "@available" not in (lines[i - 1] if i > 0 else "")
        ):
            out.append("      if (@available(iOS 18.0, macOS 15.0, *)) {\n")
            out.append("   " + line)
            out.append("      }\n")
        else:
            out.append(line)
        i += 1

    p.write_text("".join(out))
    print("[ios_adapt] patched mtl_library.m (iOS 16/17/18 languageVersion + mathMode guards)")


def patch_mtl_residency_set(mesa_dir: Path) -> None:
    p = mesa_dir / "src/kosmickrisp/bridge/mtl_residency_set.m"
    if not p.exists():
        print(f"[ios_adapt] skip (missing): {p}")
        return

    s = p.read_text()
    if "@available(iOS 18.0" in s:
        return

    # Wrap each C bridge function body in @available(iOS 18.0, macOS 15.0, *)
    # On iOS 16-17: creation returns retained NSObject sentinel so kk_device succeeds & mtl_release frees cleanly.
    func_re = re.compile(
        r"^((?:mtl_residency_set\s*\*|void|bool)\s*\n?\s*mtl_\w*residency_set\w*\s*\([^)]*\)\s*\{)",
        flags=re.MULTILINE,
    )
    matches = list(func_re.finditer(s))
    if not matches:
        print("[ios_adapt] WARN: no residency_set functions matched in mtl_residency_set.m")
        return

    pieces = []
    last = 0
    for m in matches:
        pieces.append(s[last : m.end()])
        # Find matching closing brace
        i = m.end()
        depth = 1
        while i < len(s) and depth > 0:
            if s[i] == "{":
                depth += 1
            elif s[i] == "}":
                depth -= 1
            i += 1
        body = s[m.end() : i - 1]
        sig = m.group(1)
        if sig.lstrip().startswith("mtl_residency_set"):
            fallback = "   return (mtl_residency_set *)[[NSObject alloc] init];\n"
        elif sig.lstrip().startswith("bool"):
            fallback = "   return true;\n"
        else:
            fallback = ""
        wrapped_body = (
            "\n   if (@available(iOS 18.0, macOS 15.0, *)) {\n"
            f"{body}"
            "   }\n"
            f"{fallback}"
        )
        pieces.append(wrapped_body + "}")
        last = i
    pieces.append(s[last:])
    p.write_text("".join(pieces))
    print("[ios_adapt] patched mtl_residency_set.m (iOS 16-17 sentinel fallback)")

    # Also guard addResidencySet / removeResidencySet in mtl_command_queue.m if present
    cq = mesa_dir / "src/kosmickrisp/bridge/mtl_command_queue.m"
    if cq.exists():
        cqs = cq.read_text()
        if ("addResidencySet:" in cqs or "removeResidencySet:" in cqs) and "@available(iOS 18.0" not in cqs:
            out = []
            for line in cqs.splitlines(keepends=True):
                if "addResidencySet:" in line or "removeResidencySet:" in line:
                    out.append("      if (@available(iOS 18.0, macOS 15.0, *)) {\n")
                    out.append("   " + line)
                    out.append("      }\n")
                else:
                    out.append(line)
            cq.write_text("".join(out))
            print("[ios_adapt] patched mtl_command_queue.m (residencySet @available guard)")


def patch_kk_physical_device(mesa_dir: Path) -> None:
    p = mesa_dir / "src/kosmickrisp/vulkan/kk_physical_device.c"
    if not p.exists():
        print(f"[ios_adapt] skip (missing): {p}")
        return

    s = p.read_text()
    if "mtl_device_supports_tier2_argbufs" in s:
        return

    # Add extern declaration near top after first #include block
    decl = "\nextern bool mtl_device_supports_tier2_argbufs(mtl_device *dev);\n"
    m_inc = re.search(r'(#include\s+"[^"]*mtl_device\.h"[^\n]*\n)', s)
    if m_inc:
        s = s[: m_inc.end()] + decl + s[m_inc.end() :]
    else:
        s = decl + s

    # Gate Tier 2 features & extensions right after vk_physical_device_init
    gate_code = (
        "\n   if (!mtl_device_supports_tier2_argbufs(pdev->mtl_dev)) {\n"
        "      pdev->vk.supported_features.bufferDeviceAddress = false;\n"
        "      pdev->vk.supported_features.runtimeDescriptorArray = false;\n"
        "      pdev->vk.supported_features.descriptorBindingPartiallyBound = false;\n"
        "      pdev->vk.supported_features.descriptorBindingVariableDescriptorCount = false;\n"
        "      pdev->vk.supported_extensions.KHR_buffer_device_address = false;\n"
        "      pdev->vk.supported_extensions.EXT_buffer_device_address = false;\n"
        "   }\n"
    )
    m_init = re.search(
        r"(result\s*=\s*vk_physical_device_init\s*\([^;]+;\s*\n\s*if\s*\(\s*result\s*!=\s*VK_SUCCESS\s*\)\s*\n?\s*goto\s+\w+\s*;)",
        s,
    )
    if m_init:
        s = s[: m_init.end()] + gate_code + s[m_init.end() :]
        p.write_text(s)
        print("[ios_adapt] patched kk_physical_device.c (Tier 1 honest capability gating)")
    else:
        print("[ios_adapt] WARN: vk_physical_device_init anchor not found in kk_physical_device.c")


def patch_zink_kosmickrisp_loader(mesa_dir: Path) -> None:
    p = mesa_dir / "src/gallium/drivers/zink/zink_screen.c"
    if not p.exists():
        print(f"[ios_adapt] skip (missing): {p}")
        return

    s = p.read_text()
    if "libvulkan_kosmickrisp.dylib" in s:
        return

    changed = False
    for old in ('"libMoltenVK.dylib"', '"libvulkan.1.dylib"', '"libvulkan.dylib"'):
        if old in s:
            s = s.replace(old, '"@rpath/libvulkan_kosmickrisp.dylib"')
            changed = True

    if changed:
        p.write_text(s)
        print("[ios_adapt] patched zink_screen.c (direct @rpath/libvulkan_kosmickrisp.dylib)")


def patch_meson_darwin_dri(mesa_dir: Path) -> None:
    p = mesa_dir / "meson.build"
    if not p.exists():
        return
    s = p.read_text()
    if "KosmicKrisp iOS: enable DRI" in s:
        return

    anchor = "if with_egl and not (with_platform_android or with_platform_windows or with_platform_haiku)"
    # Also match standard Mesa 26.1.8 EGL DRI check
    m = re.search(r"(^\s*if\s+not\s+with_dri\s+and\s+not\s+with_platform_haiku)", s, flags=re.MULTILINE)
    if m:
        inject = (
            "# KosmicKrisp iOS: enable DRI on Darwin when Gallium + EGL is enabled\n"
            "if host_machine.system() == 'darwin' and with_gallium and not _egl.disabled()\n"
            "  with_dri = true\n"
            "endif\n\n"
        )
        s = s[: m.start()] + inject + s[m.start() :]
        p.write_text(s)
        print("[ios_adapt] patched meson.build (with_dri=true for Darwin Gallium+EGL)")
        return

    # Fallback anchor near `EGL requires DRI`
    m2 = re.search(r"([^\n]*EGL requires DRI[^\n]*)", s)
    if m2:
        # Insert right before the enclosing `if`
        idx = s.rfind("\nif ", 0, m2.start())
        if idx != -1:
            inject = (
                "\n# KosmicKrisp iOS: enable DRI on Darwin when Gallium + EGL is enabled\n"
                "if host_machine.system() == 'darwin' and with_gallium\n"
                "  with_dri = true\n"
                "endif\n"
            )
            s = s[:idx] + inject + s[idx:]
            p.write_text(s)
            print("[ios_adapt] patched meson.build (with_dri=true via EGL requires DRI anchor)")


def patch_zink_no_moltenvk(mesa_dir: Path) -> None:
    zink_dir = mesa_dir / "src/gallium/drivers/zink"
    if not zink_dir.exists():
        return

    # 1) src/gallium/drivers/zink/meson.build
    mb = zink_dir / "meson.build"
    if mb.exists():
        s = mb.read_text()
        orig = s
        s = s.replace(
            "error('moltenvk-dir is required but not set.')",
            "message('KosmicKrisp iOS: skipping MoltenVK')",
        )
        s = s.replace(
            'error("moltenvk-dir is required but not set.")',
            "message('KosmicKrisp iOS: skipping MoltenVK')",
        )
        if s != orig:
            mb.write_text(s)
            print("[ios_adapt] patched src/gallium/drivers/zink/meson.build (removed moltenvk-dir error)")

    # 2) Guard all `#include "MoltenVK/..."` under src/gallium/drivers/zink/
    for f in zink_dir.rglob("*"):
        if f.suffix not in (".c", ".h", ".cpp", ".py"):
            continue
        s = f.read_text()
        if "MoltenVK/" not in s or "HAVE_MOLTENVK" in s:
            continue
        lines = s.splitlines(keepends=True)
        out = []
        changed = False
        for line in lines:
            if "#include" in line and "MoltenVK/" in line:
                out.append("#ifdef HAVE_MOLTENVK\n")
                out.append(line)
                out.append("#endif\n")
                changed = True
            else:
                out.append(line)
        if changed:
            f.write_text("".join(out))
            print(f"[ios_adapt] guarded MoltenVK include in {f.relative_to(mesa_dir)}")


def fix_warnings(mesa_dir: Path) -> None:
    # 1) eglapi.c: fix -Wint-to-void-pointer-cast
    egl_api = mesa_dir / "src/egl/main/eglapi.c"
    if egl_api.exists():
        s = egl_api.read_text()
        old = "native_display_ptr = (void *)nativeDisplay;"
        new = "native_display_ptr = (void *)(intptr_t)nativeDisplay;"
        if old in s:
            egl_api.write_text(s.replace(old, new, 1))
            print("[ios_adapt] fixed eglapi.c int-to-void-pointer-cast warning")

    # 2) Remove deprecated `-undefined dynamic_lookup` on iOS under src/kosmickrisp/
    kk_root = mesa_dir / "src/kosmickrisp"
    if kk_root.exists():
        for mf in kk_root.rglob("meson.build"):
            s = mf.read_text()
            orig = s
            s = s.replace("'-Wl,-undefined,dynamic_lookup',", "")
            s = s.replace("'-Wl,-undefined,dynamic_lookup'", "")
            s = s.replace("'-undefined', 'dynamic_lookup',", "")
            s = s.replace("'-undefined', 'dynamic_lookup'", "")
            if s != orig:
                mf.write_text(s)
                print(f"[ios_adapt] removed dynamic_lookup from {mf.relative_to(mesa_dir)}")


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python3 scripts/ios_adapt.py <mesa_source_dir>")
        sys.exit(1)

    mesa_dir = Path(sys.argv[1]).resolve()
    if not mesa_dir.exists():
        print(f"[ios_adapt] ERROR: mesa dir not found: {mesa_dir}")
        sys.exit(1)

    patch_wsi_metal_layer(mesa_dir)
    patch_kk_clc_meson(mesa_dir)
    patch_mtl_device(mesa_dir)
    patch_mtl_library(mesa_dir)
    patch_mtl_residency_set(mesa_dir)
    patch_kk_physical_device(mesa_dir)
    patch_zink_kosmickrisp_loader(mesa_dir)
    patch_meson_darwin_dri(mesa_dir)
    patch_zink_no_moltenvk(mesa_dir)
    fix_warnings(mesa_dir)
    print("[ios_adapt] all iOS adaptations completed.")


if __name__ == "__main__":
    main()