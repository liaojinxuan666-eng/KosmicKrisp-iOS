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

# 3. src/kosmickrisp/bridge/mtl_device.m & mtl_device.h
patch_regex(
    "src/kosmickrisp/bridge/mtl_device.m",
    r"([ \t]*NSArray<id<MTLDevice>>\s*\*devs\s*=\s*\[MTLCopyAllDevices\(\)\s*autorelease\];[\s\S]*?break;\s*\}\s*\}\s*\})",
    "#if TARGET_OS_IPHONE\n"
    "   id<MTLDevice> default_dev = MTLCreateSystemDefaultDevice();\n"
    "   if (default_dev &&\n"
    "       ([default_dev supportsFamily:MTLGPUFamilyMetal3] ||\n"
    "        [default_dev supportsFamily:MTLGPUFamilyApple4])) {\n"
    "      device = (mtl_device *)default_dev;\n"
    "   } else if (default_dev) {\n"
    "      [default_dev release];\n"
    "   }\n"
    "#else\n"
    r"\1"
    "\n#endif",
    "mtl_device iOS + A11/A12+ enum",
)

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

mtl_dev_h = mesa_dir / "src/kosmickrisp/bridge/mtl_device.h"
mtl_dev_m = mesa_dir / "src/kosmickrisp/bridge/mtl_device.m"
if "mtl_device_supports_tier2_argbufs" not in mtl_dev_h.read_text(encoding="utf-8"):
    h_text = mtl_dev_h.read_text(encoding="utf-8")
    if any(line.strip().startswith("#endif") for line in h_text.splitlines()[-3:]):
        h_text = re.sub(
            r"(#endif\s*)$",
            "\nbool mtl_device_supports_tier2_argbufs(mtl_device *dev_handle);\n\\1",
            h_text,
            count=1,
        )
    else:
        h_text += "\nbool mtl_device_supports_tier2_argbufs(mtl_device *dev_handle);\n"
    mtl_dev_h.write_text(h_text, encoding="utf-8")

    m_text = mtl_dev_m.read_text(encoding="utf-8")
    m_text += (
        "\nbool\n"
        "mtl_device_supports_tier2_argbufs(mtl_device *dev_handle)\n"
        "{\n"
        "   id<MTLDevice> device = (id<MTLDevice>)dev_handle;\n"
        "   return device && device.argumentBuffersSupport >= MTLArgumentBuffersTier2;\n"
        "}\n"
    )
    mtl_dev_m.write_text(m_text, encoding="utf-8")
    print("[ok] added mtl_device_supports_tier2_argbufs()")

# 4. src/kosmickrisp/bridge/mtl_library.m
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

# 5. src/kosmickrisp/bridge/mtl_residency_set.m (iOS 16-18+)
res_m = mesa_dir / "src/kosmickrisp/bridge/mtl_residency_set.m"
res_m.write_text(
    """/*
 * Copyright 2025 LunarG, Inc.
 * Copyright 2025 Google LLC
 * SPDX-License-Identifier: MIT
 */

#include "mtl_residency_set.h"

#include <Foundation/Foundation.h>
#include <Metal/MTLDevice.h>
#include <Metal/MTLResidencySet.h>

mtl_residency_set *
mtl_new_residency_set(mtl_device *device)
{
   if (@available(iOS 18.0, macOS 15.0, *)) {
      @autoreleasepool {
         id<MTLDevice> dev = (id<MTLDevice>)device;
         MTLResidencySetDescriptor *setDescriptor = [[[MTLResidencySetDescriptor alloc] init] autorelease];
         setDescriptor.initialCapacity = 100;
         NSError *error = nil;
         id<MTLResidencySet> set = [dev newResidencySetWithDescriptor:setDescriptor
                                                                error:&error];
         if (error != nil) {
            fprintf(stderr, "Failed to create MTLResidencySet: %s\\n", [error.localizedDescription UTF8String]);
         }
         return set;
      }
   }
   return (mtl_residency_set *)[[NSObject alloc] init];
}

void
mtl_residency_set_add_allocation(mtl_residency_set *residency_set,
                                 mtl_allocation *allocation)
{
   if (@available(iOS 18.0, macOS 15.0, *)) {
      if (!residency_set) return;
      @autoreleasepool {
         id<MTLResidencySet> set = (id<MTLResidencySet>)residency_set;
         id<MTLAllocation> alloc = (id<MTLAllocation>)allocation;
         [set addAllocation:alloc];
      }
   }
}

void
mtl_residency_set_remove_allocation(mtl_residency_set *residency_set,
                                    mtl_allocation *allocation)
{
   if (@available(iOS 18.0, macOS 15.0, *)) {
      if (!residency_set) return;
      @autoreleasepool {
         id<MTLResidencySet> set = (id<MTLResidencySet>)residency_set;
         id<MTLAllocation> alloc = (id<MTLAllocation>)allocation;
         [set removeAllocation:alloc];
      }
   }
}

void
mtl_residency_set_commit(mtl_residency_set *residency_set)
{
   if (@available(iOS 18.0, macOS 15.0, *)) {
      if (!residency_set) return;
      @autoreleasepool {
         id<MTLResidencySet> set = (id<MTLResidencySet>)residency_set;
         [set commit];
      }
   }
}

void
mtl_residency_set_request_residency(mtl_residency_set *residency_set)
{
   if (@available(iOS 18.0, macOS 15.0, *)) {
      if (!residency_set) return;
      @autoreleasepool {
         id<MTLResidencySet> set = (id<MTLResidencySet>)residency_set;
         [set requestResidency];
      }
   }
}

void
mtl_residency_set_end_residency(mtl_residency_set *residency_set)
{
   if (@available(iOS 18.0, macOS 15.0, *)) {
      if (!residency_set) return;
      @autoreleasepool {
         id<MTLResidencySet> set = (id<MTLResidencySet>)residency_set;
         [set endResidency];
      }
   }
}
""",
    encoding="utf-8",
)
print("[ok] adapted: src/kosmickrisp/bridge/mtl_residency_set.m (iOS 16-18+)")

# 6. A11/A12 Tier 1 能力诚实上报
phys_h = mesa_dir / "src/kosmickrisp/vulkan/kk_physical_device.h"
phys_c = mesa_dir / "src/kosmickrisp/vulkan/kk_physical_device.c"
hm = re.search(r"\bmtl_device\s*\*(\w+)\s*;", phys_h.read_text(encoding="utf-8"))
if not hm:
    raise RuntimeError("mtl_device* field not found in kk_physical_device.h")
mtl_field = hm.group(1)

pc_text = phys_c.read_text(encoding="utf-8")
if "mtl_device_supports_tier2_argbufs" not in pc_text:
    pm = re.search(
        r"([ \t]*)(?:VkResult\s+)?(\w+)\s*=\s*vk_physical_device_init\(\s*&(\w+)->vk\b[\s\S]*?\);",
        pc_text,
    )
    if not pm:
        raise RuntimeError("vk_physical_device_init pattern not found in kk_physical_device.c")
    indent, res_var, pdev_var = pm.group(1), pm.group(2), pm.group(3)
    gating_code = (
        f"\n{indent}extern bool mtl_device_supports_tier2_argbufs(mtl_device *dev_handle);\n"
        f"{indent}if ({res_var} == VK_SUCCESS && !mtl_device_supports_tier2_argbufs({pdev_var}->{mtl_field})) {{\n"
        f"{indent}   {pdev_var}->vk.supported_features.bufferDeviceAddress = false;\n"
        f"{indent}   {pdev_var}->vk.supported_features.bufferDeviceAddressCaptureReplay = false;\n"
        f"{indent}   {pdev_var}->vk.supported_features.bufferDeviceAddressMultiDevice = false;\n"
        f"{indent}   {pdev_var}->vk.supported_features.runtimeDescriptorArray = false;\n"
        f"{indent}   {pdev_var}->vk.supported_features.descriptorBindingPartiallyBound = false;\n"
        f"{indent}   {pdev_var}->vk.supported_features.descriptorBindingVariableDescriptorCount = false;\n"
        f"{indent}   {pdev_var}->vk.supported_extensions.KHR_buffer_device_address = false;\n"
        f"{indent}   {pdev_var}->vk.supported_extensions.EXT_buffer_device_address = false;\n"
        f"{indent}}}\n"
    )
    pc_text = pc_text[:pm.end()] + gating_code + pc_text[pm.end():]
    phys_c.write_text(pc_text, encoding="utf-8")
    print(f"[ok] added Tier 1 capability gating in kk_physical_device.c ({pdev_var}->{mtl_field})")

# 7. Zink on iOS: 直接 dlopen KosmicKrisp（省去独立 Vulkan Loader）
zink_screen = mesa_dir / "src/gallium/drivers/zink/zink_screen.c"
if zink_screen.exists():
    zt = zink_screen.read_text(encoding="utf-8")
    if "libvulkan_kosmickrisp.dylib" not in zt:
        zt_new, c1 = re.subn(
            r'libvulkan\.1\.dylib',
            '@rpath/libvulkan_kosmickrisp.dylib',
            zt,
        )
        zt_new, c2 = re.subn(
            r'util_dl_get_proc_address\(([^,]+),\s*"vkGetInstanceProcAddr"\)',
            r'(util_dl_get_proc_address(\1, "vkGetInstanceProcAddr") ? util_dl_get_proc_address(\1, "vkGetInstanceProcAddr") : util_dl_get_proc_address(\1, "vk_icdGetInstanceProcAddr"))',
            zt_new,
        )
        if c1 > 0 or c2 > 0:
            zink_screen.write_text(zt_new, encoding="utf-8")
            print(f"[ok] zink direct KosmicKrisp binding (lib={c1}, proc={c2}): zink_screen.c")

# 8. meson.build: 允许 Darwin/iOS 在无 GLX 时开启 Gallium + EGL (Zink)
patch_regex(
    "meson.build",
    r"^([ \t]*)(with_egl\s*=\s*get_option\('egl'\))",
    r"\1if host_machine.system() == 'darwin' and with_gallium and get_option('egl').enabled()\n"
    r"\1  with_dri = true\n"
    r"\1endif\n"
    r"\1\2",
    "meson enable with_dri for darwin+gallium+egl",
)

# 9. src/gallium/drivers/zink/meson.build: 使用 KosmicKrisp 时无需 MoltenVK
patch_regex(
    "src/gallium/drivers/zink/meson.build",
    r"error\([^)]*moltenvk-dir is required[^)]*\)",
    "message('KosmicKrisp iOS: skipping MoltenVK')",
    "zink drop moltenvk-dir requirement",
    required=True,
)

# 10. src/gallium/drivers/zink: 彻底移除对 MoltenVK/mvk_vulkan.h 的强制依赖
for zp in sorted((mesa_dir / "src/gallium/drivers/zink").rglob("*")):
    if zp.is_file() and zp.suffix in (".py", ".c", ".h", ".cpp"):
        zt = zp.read_text(encoding="utf-8", errors="ignore")
        if "MoltenVK/" in zt and "HAVE_MOLTENVK" not in zt:
            zt_new, cnt = re.subn(
                r'^([ \t]*#include\s+[<"]MoltenVK/[^>"]+[>"])',
                r'#ifdef HAVE_MOLTENVK\n\1\n#endif',
                zt,
                flags=re.M,
            )
            if cnt > 0:
                zp.write_text(zt_new, encoding="utf-8")
                print(f"[ok] guarded {cnt} MoltenVK include(s) in {zp.relative_to(mesa_dir)}")