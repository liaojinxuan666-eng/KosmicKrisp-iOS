#define VK_USE_PLATFORM_METAL_EXT
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan.h>
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "tri_vert_spv.h"
#include "tri_frag_spv.h"

#define CHECK_VK(call, msg) do {                                           \
    VkResult _r = (call);                                                  \
    if (_r != VK_SUCCESS) {                                                \
        fprintf(stderr, "[GFX FAIL] %s (VkResult = %d)\n", (msg), (int)_r);\
        return -1;                                                         \
    }                                                                      \
} while (0)

typedef struct {
    void *lib;
    VkInstance instance;
    VkPhysicalDevice phys;
    VkDevice device;
    VkQueue queue;
    VkSurfaceKHR surface;
    VkSwapchainKHR swapchain;
    VkExtent2D extent;
    VkFormat format;
    uint32_t img_count;
    VkImage images[8];
    VkImageView views[8];
    VkFramebuffer fbs[8];
    VkRenderPass render_pass;
    VkPipelineLayout pipe_layout;
    VkPipeline pipeline;
    VkCommandPool cmd_pool;
    VkCommandBuffer cmd;
    VkSemaphore img_avail;
    VkSemaphore render_done;
    VkFence in_flight;

    PFN_vkGetDeviceProcAddr vkGetDeviceProcAddr;
    PFN_vkDestroyInstance vkDestroyInstance;
    PFN_vkDestroySurfaceKHR vkDestroySurfaceKHR;
    PFN_vkDestroyDevice vkDestroyDevice;
    PFN_vkDeviceWaitIdle vkDeviceWaitIdle;
    PFN_vkAcquireNextImageKHR vkAcquireNextImageKHR;
    PFN_vkQueueSubmit vkQueueSubmit;
    PFN_vkQueuePresentKHR vkQueuePresentKHR;
    PFN_vkWaitForFences vkWaitForFences;
    PFN_vkResetFences vkResetFences;
    PFN_vkResetCommandBuffer vkResetCommandBuffer;
    PFN_vkBeginCommandBuffer vkBeginCommandBuffer;
    PFN_vkEndCommandBuffer vkEndCommandBuffer;
    PFN_vkCmdBeginRenderPass vkCmdBeginRenderPass;
    PFN_vkCmdEndRenderPass vkCmdEndRenderPass;
    PFN_vkCmdBindPipeline vkCmdBindPipeline;
    PFN_vkCmdPushConstants vkCmdPushConstants;
    PFN_vkCmdDraw vkCmdDraw;
} TriCtx;

static TriCtx g_ctx;
static int g_ready = 0;

static VkShaderModule create_shader(VkDevice dev, PFN_vkCreateShaderModule fn,
                                    const unsigned char *bytes, unsigned int len) {
    uint32_t *aligned = malloc(len);
    memcpy(aligned, bytes, len);
    VkShaderModuleCreateInfo ci = {
        .sType = VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,
        .codeSize = len,
        .pCode = aligned,
    };
    VkShaderModule sm = VK_NULL_HANDLE;
    VkResult r = fn(dev, &ci, NULL, &sm);
    free(aligned);
    return (r == VK_SUCCESS) ? sm : VK_NULL_HANDLE;
}

int vk_tri_init(const char *icd_path, void *ca_metal_layer, uint32_t width, uint32_t height) {
    memset(&g_ctx, 0, sizeof(g_ctx));
    g_ready = 0;

    printf("\n=== Vulkan Graphics (WSI + Triangle) Init ===\n");
    g_ctx.lib = dlopen(icd_path, RTLD_NOW | RTLD_LOCAL);
    if (!g_ctx.lib) {
        fprintf(stderr, "[GFX FAIL] dlopen: %s\n", dlerror());
        return -1;
    }

    PFN_vkGetInstanceProcAddr get_iproc =
        (PFN_vkGetInstanceProcAddr)dlsym(g_ctx.lib, "vk_icdGetInstanceProcAddr");
    if (!get_iproc) get_iproc = (PFN_vkGetInstanceProcAddr)dlsym(g_ctx.lib, "vkGetInstanceProcAddr");
    if (!get_iproc) return -1;

    PFN_vkCreateInstance vkCreateInstance =
        (PFN_vkCreateInstance)get_iproc(VK_NULL_HANDLE, "vkCreateInstance");

    const char *inst_exts[] = {
        VK_KHR_SURFACE_EXTENSION_NAME,
        VK_EXT_METAL_SURFACE_EXTENSION_NAME,
    };
    VkApplicationInfo app = {
        .sType = VK_STRUCTURE_TYPE_APPLICATION_INFO,
        .pApplicationName = "KosmicKrispTri",
        .apiVersion = VK_API_VERSION_1_2,
    };
    VkInstanceCreateInfo ici = {
        .sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,
        .pApplicationInfo = &app,
        .enabledExtensionCount = 2,
        .ppEnabledExtensionNames = inst_exts,
    };
    CHECK_VK(vkCreateInstance(&ici, NULL, &g_ctx.instance), "vkCreateInstance(WSI)");

#define LOAD_I(fn) PFN_##fn fn = (PFN_##fn)get_iproc(g_ctx.instance, #fn); \
    if (!fn) { fprintf(stderr, "[GFX FAIL] missing %s\n", #fn); return -1; }

    LOAD_I(vkEnumeratePhysicalDevices);
    LOAD_I(vkGetPhysicalDeviceQueueFamilyProperties);
    LOAD_I(vkCreateDevice);
    LOAD_I(vkCreateMetalSurfaceEXT);
    LOAD_I(vkGetPhysicalDeviceSurfaceSupportKHR);
    LOAD_I(vkGetPhysicalDeviceSurfaceCapabilitiesKHR);
    LOAD_I(vkGetPhysicalDeviceSurfaceFormatsKHR);
    g_ctx.vkGetDeviceProcAddr = (PFN_vkGetDeviceProcAddr)get_iproc(g_ctx.instance, "vkGetDeviceProcAddr");
    g_ctx.vkDestroyInstance = (PFN_vkDestroyInstance)get_iproc(g_ctx.instance, "vkDestroyInstance");
    g_ctx.vkDestroySurfaceKHR = (PFN_vkDestroySurfaceKHR)get_iproc(g_ctx.instance, "vkDestroySurfaceKHR");

    VkMetalSurfaceCreateInfoEXT sci = {
        .sType = VK_STRUCTURE_TYPE_METAL_SURFACE_CREATE_INFO_EXT,
        .pLayer = ca_metal_layer,
    };
    CHECK_VK(vkCreateMetalSurfaceEXT(g_ctx.instance, &sci, NULL, &g_ctx.surface), "vkCreateMetalSurfaceEXT");
    printf("[GFX PASS] VK_EXT_metal_surface created\n");

    uint32_t dev_cnt = 1;
    CHECK_VK(vkEnumeratePhysicalDevices(g_ctx.instance, &dev_cnt, &g_ctx.phys), "vkEnumeratePhysicalDevices");

    uint32_t qf_cnt = 0;
    vkGetPhysicalDeviceQueueFamilyProperties(g_ctx.phys, &qf_cnt, NULL);
    VkQueueFamilyProperties *qfs = calloc(qf_cnt, sizeof(*qfs));
    vkGetPhysicalDeviceQueueFamilyProperties(g_ctx.phys, &qf_cnt, qfs);
    uint32_t gfx_qf = UINT32_MAX;
    for (uint32_t i = 0; i < qf_cnt; ++i) {
        VkBool32 present = VK_FALSE;
        vkGetPhysicalDeviceSurfaceSupportKHR(g_ctx.phys, i, g_ctx.surface, &present);
        if ((qfs[i].queueFlags & VK_QUEUE_GRAPHICS_BIT) && present) {
            gfx_qf = i;
            break;
        }
    }
    free(qfs);
    if (gfx_qf == UINT32_MAX) {
        fprintf(stderr, "[GFX FAIL] No graphics+present queue family\n");
        return -1;
    }

    float prio = 1.0f;
    VkDeviceQueueCreateInfo qci = {
        .sType = VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,
        .queueFamilyIndex = gfx_qf,
        .queueCount = 1,
        .pQueuePriorities = &prio,
    };
    const char *dev_exts[] = { VK_KHR_SWAPCHAIN_EXTENSION_NAME };
    VkDeviceCreateInfo dci = {
        .sType = VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,
        .queueCreateInfoCount = 1,
        .pQueueCreateInfos = &qci,
        .enabledExtensionCount = 1,
        .ppEnabledExtensionNames = dev_exts,
    };
    CHECK_VK(vkCreateDevice(g_ctx.phys, &dci, NULL, &g_ctx.device), "vkCreateDevice(swapchain)");

#define LOAD_D(fn) PFN_##fn fn = (PFN_##fn)g_ctx.vkGetDeviceProcAddr(g_ctx.device, #fn); \
    if (!fn) { fprintf(stderr, "[GFX FAIL] missing %s\n", #fn); return -1; }

    LOAD_D(vkGetDeviceQueue);
    LOAD_D(vkCreateSwapchainKHR);
    LOAD_D(vkGetSwapchainImagesKHR);
    LOAD_D(vkCreateImageView);
    LOAD_D(vkCreateRenderPass);
    LOAD_D(vkCreateFramebuffer);
    LOAD_D(vkCreateShaderModule);
    LOAD_D(vkDestroyShaderModule);
    LOAD_D(vkCreatePipelineLayout);
    LOAD_D(vkCreateGraphicsPipelines);
    LOAD_D(vkCreateCommandPool);
    LOAD_D(vkAllocateCommandBuffers);
    LOAD_D(vkCreateSemaphore);
    LOAD_D(vkCreateFence);

    g_ctx.vkDestroyDevice = (PFN_vkDestroyDevice)g_ctx.vkGetDeviceProcAddr(g_ctx.device, "vkDestroyDevice");
    g_ctx.vkDeviceWaitIdle = (PFN_vkDeviceWaitIdle)g_ctx.vkGetDeviceProcAddr(g_ctx.device, "vkDeviceWaitIdle");
    g_ctx.vkAcquireNextImageKHR = (PFN_vkAcquireNextImageKHR)g_ctx.vkGetDeviceProcAddr(g_ctx.device, "vkAcquireNextImageKHR");
    g_ctx.vkQueueSubmit = (PFN_vkQueueSubmit)g_ctx.vkGetDeviceProcAddr(g_ctx.device, "vkQueueSubmit");
    g_ctx.vkQueuePresentKHR = (PFN_vkQueuePresentKHR)g_ctx.vkGetDeviceProcAddr(g_ctx.device, "vkQueuePresentKHR");
    g_ctx.vkWaitForFences = (PFN_vkWaitForFences)g_ctx.vkGetDeviceProcAddr(g_ctx.device, "vkWaitForFences");
    g_ctx.vkResetFences = (PFN_vkResetFences)g_ctx.vkGetDeviceProcAddr(g_ctx.device, "vkResetFences");
    g_ctx.vkResetCommandBuffer = (PFN_vkResetCommandBuffer)g_ctx.vkGetDeviceProcAddr(g_ctx.device, "vkResetCommandBuffer");
    g_ctx.vkBeginCommandBuffer = (PFN_vkBeginCommandBuffer)g_ctx.vkGetDeviceProcAddr(g_ctx.device, "vkBeginCommandBuffer");
    g_ctx.vkEndCommandBuffer = (PFN_vkEndCommandBuffer)g_ctx.vkGetDeviceProcAddr(g_ctx.device, "vkEndCommandBuffer");
    g_ctx.vkCmdBeginRenderPass = (PFN_vkCmdBeginRenderPass)g_ctx.vkGetDeviceProcAddr(g_ctx.device, "vkCmdBeginRenderPass");
    g_ctx.vkCmdEndRenderPass = (PFN_vkCmdEndRenderPass)g_ctx.vkGetDeviceProcAddr(g_ctx.device, "vkCmdEndRenderPass");
    g_ctx.vkCmdBindPipeline = (PFN_vkCmdBindPipeline)g_ctx.vkGetDeviceProcAddr(g_ctx.device, "vkCmdBindPipeline");
    g_ctx.vkCmdPushConstants = (PFN_vkCmdPushConstants)g_ctx.vkGetDeviceProcAddr(g_ctx.device, "vkCmdPushConstants");
    g_ctx.vkCmdDraw = (PFN_vkCmdDraw)g_ctx.vkGetDeviceProcAddr(g_ctx.device, "vkCmdDraw");

    vkGetDeviceQueue(g_ctx.device, gfx_qf, 0, &g_ctx.queue);

    VkSurfaceCapabilitiesKHR caps;
    CHECK_VK(vkGetPhysicalDeviceSurfaceCapabilitiesKHR(g_ctx.phys, g_ctx.surface, &caps), "SurfaceCapabilities");
    uint32_t fmt_cnt = 0;
    vkGetPhysicalDeviceSurfaceFormatsKHR(g_ctx.phys, g_ctx.surface, &fmt_cnt, NULL);
    VkSurfaceFormatKHR *fmts = calloc(fmt_cnt, sizeof(*fmts));
    vkGetPhysicalDeviceSurfaceFormatsKHR(g_ctx.phys, g_ctx.surface, &fmt_cnt, fmts);
    VkSurfaceFormatKHR chosen = fmts[0];
    for (uint32_t i = 0; i < fmt_cnt; ++i) {
        if (fmts[i].format == VK_FORMAT_B8G8R8A8_UNORM) { chosen = fmts[i]; break; }
    }
    free(fmts);
    g_ctx.format = chosen.format;

    if (caps.currentExtent.width != UINT32_MAX && caps.currentExtent.width > 0) {
        g_ctx.extent = caps.currentExtent;
    } else {
        g_ctx.extent.width = width;
        g_ctx.extent.height = height;
    }

    uint32_t min_imgs = caps.minImageCount + 1;
    if (caps.maxImageCount > 0 && min_imgs > caps.maxImageCount) min_imgs = caps.maxImageCount;

    VkSwapchainCreateInfoKHR swci = {
        .sType = VK_STRUCTURE_TYPE_SWAPCHAIN_CREATE_INFO_KHR,
        .surface = g_ctx.surface,
        .minImageCount = min_imgs,
        .imageFormat = chosen.format,
        .imageColorSpace = chosen.colorSpace,
        .imageExtent = g_ctx.extent,
        .imageArrayLayers = 1,
        .imageUsage = VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT,
        .imageSharingMode = VK_SHARING_MODE_EXCLUSIVE,
        .preTransform = caps.currentTransform,
        .compositeAlpha = VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR,
        .presentMode = VK_PRESENT_MODE_FIFO_KHR,
        .clipped = VK_TRUE,
    };
    CHECK_VK(vkCreateSwapchainKHR(g_ctx.device, &swci, NULL, &g_ctx.swapchain), "vkCreateSwapchainKHR");

    g_ctx.img_count = 8;
    CHECK_VK(vkGetSwapchainImagesKHR(g_ctx.device, g_ctx.swapchain, &g_ctx.img_count, g_ctx.images), "GetSwapchainImages");
    printf("[GFX PASS] Swapchain created (%ux%u, %u images, fmt=%d)\n",
           g_ctx.extent.width, g_ctx.extent.height, g_ctx.img_count, (int)g_ctx.format);

    VkAttachmentDescription att = {
        .format = g_ctx.format,
        .samples = VK_SAMPLE_COUNT_1_BIT,
        .loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR,
        .storeOp = VK_ATTACHMENT_STORE_OP_STORE,
        .stencilLoadOp = VK_ATTACHMENT_LOAD_OP_DONT_CARE,
        .stencilStoreOp = VK_ATTACHMENT_STORE_OP_DONT_CARE,
        .initialLayout = VK_IMAGE_LAYOUT_UNDEFINED,
        .finalLayout = VK_IMAGE_LAYOUT_PRESENT_SRC_KHR,
    };
    VkAttachmentReference att_ref = { .attachment = 0, .layout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL };
    VkSubpassDescription subpass = {
        .pipelineBindPoint = VK_PIPELINE_BIND_POINT_GRAPHICS,
        .colorAttachmentCount = 1,
        .pColorAttachments = &att_ref,
    };
    VkSubpassDependency dep = {
        .srcSubpass = VK_SUBPASS_EXTERNAL,
        .dstSubpass = 0,
        .srcStageMask = VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT,
        .dstStageMask = VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT,
        .dstAccessMask = VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT,
    };
    VkRenderPassCreateInfo rpci = {
        .sType = VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO,
        .attachmentCount = 1,
        .pAttachments = &att,
        .subpassCount = 1,
        .pSubpasses = &subpass,
        .dependencyCount = 1,
        .pDependencies = &dep,
    };
    CHECK_VK(vkCreateRenderPass(g_ctx.device, &rpci, NULL, &g_ctx.render_pass), "vkCreateRenderPass");

    for (uint32_t i = 0; i < g_ctx.img_count; ++i) {
        VkImageViewCreateInfo ivci = {
            .sType = VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO,
            .image = g_ctx.images[i],
            .viewType = VK_IMAGE_VIEW_TYPE_2D,
            .format = g_ctx.format,
            .subresourceRange = { VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1 },
        };
        CHECK_VK(vkCreateImageView(g_ctx.device, &ivci, NULL, &g_ctx.views[i]), "vkCreateImageView");

        VkFramebufferCreateInfo fbci = {
            .sType = VK_STRUCTURE_TYPE_FRAMEBUFFER_CREATE_INFO,
            .renderPass = g_ctx.render_pass,
            .attachmentCount = 1,
            .pAttachments = &g_ctx.views[i],
            .width = g_ctx.extent.width,
            .height = g_ctx.extent.height,
            .layers = 1,
        };
        CHECK_VK(vkCreateFramebuffer(g_ctx.device, &fbci, NULL, &g_ctx.fbs[i]), "vkCreateFramebuffer");
    }

    VkShaderModule vs = create_shader(g_ctx.device, vkCreateShaderModule, tri_vert_spv, tri_vert_spv_len);
    VkShaderModule fs = create_shader(g_ctx.device, vkCreateShaderModule, tri_frag_spv, tri_frag_spv_len);
    if (!vs || !fs) { fprintf(stderr, "[GFX FAIL] shader module creation failed\n"); return -1; }

    VkPipelineShaderStageCreateInfo stages[2] = {
        { .sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, .stage = VK_SHADER_STAGE_VERTEX_BIT, .module = vs, .pName = "main" },
        { .sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, .stage = VK_SHADER_STAGE_FRAGMENT_BIT, .module = fs, .pName = "main" },
    };
    VkPipelineVertexInputStateCreateInfo vi = { .sType = VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO };
    VkPipelineInputAssemblyStateCreateInfo ia = {
        .sType = VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO,
        .topology = VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST,
    };
    VkViewport vp = { 0, 0, (float)g_ctx.extent.width, (float)g_ctx.extent.height, 0.0f, 1.0f };
    VkRect2D sc = { {0, 0}, g_ctx.extent };
    VkPipelineViewportStateCreateInfo vps = {
        .sType = VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO,
        .viewportCount = 1, .pViewports = &vp,
        .scissorCount = 1, .pScissors = &sc,
    };
    VkPipelineRasterizationStateCreateInfo rs = {
        .sType = VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO,
        .polygonMode = VK_POLYGON_MODE_FILL,
        .cullMode = VK_CULL_MODE_NONE,
        .frontFace = VK_FRONT_FACE_CLOCKWISE,
        .lineWidth = 1.0f,
    };
    VkPipelineMultisampleStateCreateInfo ms = {
        .sType = VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO,
        .rasterizationSamples = VK_SAMPLE_COUNT_1_BIT,
    };
    VkPipelineColorBlendAttachmentState cba = {
        .colorWriteMask = VK_COLOR_COMPONENT_R_BIT | VK_COLOR_COMPONENT_G_BIT |
                          VK_COLOR_COMPONENT_B_BIT | VK_COLOR_COMPONENT_A_BIT,
    };
    VkPipelineColorBlendStateCreateInfo cb = {
        .sType = VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO,
        .attachmentCount = 1,
        .pAttachments = &cba,
    };

    VkPushConstantRange pcr = {
        .stageFlags = VK_SHADER_STAGE_VERTEX_BIT,
        .offset = 0,
        .size = sizeof(float),
    };
    VkPipelineLayoutCreateInfo plci = {
        .sType = VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,
        .pushConstantRangeCount = 1,
        .pPushConstantRanges = &pcr,
    };
    CHECK_VK(vkCreatePipelineLayout(g_ctx.device, &plci, NULL, &g_ctx.pipe_layout), "vkCreatePipelineLayout");

    VkGraphicsPipelineCreateInfo gpci = {
        .sType = VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO,
        .stageCount = 2,
        .pStages = stages,
        .pVertexInputState = &vi,
        .pInputAssemblyState = &ia,
        .pViewportState = &vps,
        .pRasterizationState = &rs,
        .pMultisampleState = &ms,
        .pColorBlendState = &cb,
        .layout = g_ctx.pipe_layout,
        .renderPass = g_ctx.render_pass,
        .subpass = 0,
    };
    CHECK_VK(vkCreateGraphicsPipelines(g_ctx.device, VK_NULL_HANDLE, 1, &gpci, NULL, &g_ctx.pipeline), "vkCreateGraphicsPipelines");
    vkDestroyShaderModule(g_ctx.device, vs, NULL);
    vkDestroyShaderModule(g_ctx.device, fs, NULL);
    printf("[GFX PASS] Graphics Pipeline built (NIR -> MSL -> A12 GPU)\n");

    VkCommandPoolCreateInfo cpci = {
        .sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,
        .flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT,
        .queueFamilyIndex = gfx_qf,
    };
    CHECK_VK(vkCreateCommandPool(g_ctx.device, &cpci, NULL, &g_ctx.cmd_pool), "vkCreateCommandPool");

    VkCommandBufferAllocateInfo cbai = {
        .sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,
        .commandPool = g_ctx.cmd_pool,
        .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY,
        .commandBufferCount = 1,
    };
    CHECK_VK(vkAllocateCommandBuffers(g_ctx.device, &cbai, &g_ctx.cmd), "vkAllocateCommandBuffers");

    VkSemaphoreCreateInfo semci = { .sType = VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO };
    VkFenceCreateInfo fci = {
        .sType = VK_STRUCTURE_TYPE_FENCE_CREATE_INFO,
        .flags = VK_FENCE_CREATE_SIGNALED_BIT,
    };
    CHECK_VK(vkCreateSemaphore(g_ctx.device, &semci, NULL, &g_ctx.img_avail), "vkCreateSemaphore(avail)");
    CHECK_VK(vkCreateSemaphore(g_ctx.device, &semci, NULL, &g_ctx.render_done), "vkCreateSemaphore(done)");
    CHECK_VK(vkCreateFence(g_ctx.device, &fci, NULL, &g_ctx.in_flight), "vkCreateFence");

    g_ready = 1;
    printf("[GFX PASS] Ready! Rendering 60fps Vulkan triangle...\n");
    return 0;
}

int vk_tri_draw_frame(float angle) {
    if (!g_ready) return -1;

    CHECK_VK(g_ctx.vkWaitForFences(g_ctx.device, 1, &g_ctx.in_flight, VK_TRUE, 2000000000ULL), "WaitFence");
    CHECK_VK(g_ctx.vkResetFences(g_ctx.device, 1, &g_ctx.in_flight), "ResetFence");

    uint32_t idx = 0;
    VkResult ar = g_ctx.vkAcquireNextImageKHR(g_ctx.device, g_ctx.swapchain, 2000000000ULL,
                                              g_ctx.img_avail, VK_NULL_HANDLE, &idx);
    if (ar != VK_SUCCESS && ar != VK_SUBOPTIMAL_KHR) {
        fprintf(stderr, "[GFX FAIL] AcquireNextImage=%d\n", (int)ar);
        return -1;
    }

    CHECK_VK(g_ctx.vkResetCommandBuffer(g_ctx.cmd, 0), "ResetCmd");
    VkCommandBufferBeginInfo bi = { .sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO };
    CHECK_VK(g_ctx.vkBeginCommandBuffer(g_ctx.cmd, &bi), "BeginCmd");

    VkClearValue clear = { .color = {{ 0.05f, 0.07f, 0.13f, 1.0f }} };
    VkRenderPassBeginInfo rpbi = {
        .sType = VK_STRUCTURE_TYPE_RENDER_PASS_BEGIN_INFO,
        .renderPass = g_ctx.render_pass,
        .framebuffer = g_ctx.fbs[idx],
        .renderArea = { {0, 0}, g_ctx.extent },
        .clearValueCount = 1,
        .pClearValues = &clear,
    };
    g_ctx.vkCmdBeginRenderPass(g_ctx.cmd, &rpbi, VK_SUBPASS_CONTENTS_INLINE);
    g_ctx.vkCmdBindPipeline(g_ctx.cmd, VK_PIPELINE_BIND_POINT_GRAPHICS, g_ctx.pipeline);
    g_ctx.vkCmdPushConstants(g_ctx.cmd, g_ctx.pipe_layout, VK_SHADER_STAGE_VERTEX_BIT, 0, sizeof(float), &angle);
    g_ctx.vkCmdDraw(g_ctx.cmd, 3, 1, 0, 0);
    g_ctx.vkCmdEndRenderPass(g_ctx.cmd);
    CHECK_VK(g_ctx.vkEndCommandBuffer(g_ctx.cmd), "EndCmd");

    VkPipelineStageFlags wait_stage = VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT;
    VkSubmitInfo si = {
        .sType = VK_STRUCTURE_TYPE_SUBMIT_INFO,
        .waitSemaphoreCount = 1,
        .pWaitSemaphores = &g_ctx.img_avail,
        .pWaitDstStageMask = &wait_stage,
        .commandBufferCount = 1,
        .pCommandBuffers = &g_ctx.cmd,
        .signalSemaphoreCount = 1,
        .pSignalSemaphores = &g_ctx.render_done,
    };
    CHECK_VK(g_ctx.vkQueueSubmit(g_ctx.queue, 1, &si, g_ctx.in_flight), "QueueSubmit");

    VkPresentInfoKHR pi = {
        .sType = VK_STRUCTURE_TYPE_PRESENT_INFO_KHR,
        .waitSemaphoreCount = 1,
        .pWaitSemaphores = &g_ctx.render_done,
        .swapchainCount = 1,
        .pSwapchains = &g_ctx.swapchain,
        .pImageIndices = &idx,
    };
    VkResult pr = g_ctx.vkQueuePresentKHR(g_ctx.queue, &pi);
    if (pr != VK_SUCCESS && pr != VK_SUBOPTIMAL_KHR) {
        fprintf(stderr, "[GFX FAIL] QueuePresent=%d\n", (int)pr);
        return -1;
    }
    return 0;
}