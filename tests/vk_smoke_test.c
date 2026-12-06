#define VK_NO_PROTOTYPES
#include <vulkan/vulkan.h>
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "add_comp_spv.h"

#define CHECK_VK(call, msg) do {                                         \
    VkResult _r = (call);                                                \
    if (_r != VK_SUCCESS) {                                              \
        fprintf(stderr, "[FAIL] %s (VkResult = %d)\n", (msg), (int)_r);  \
        return 1;                                                        \
    }                                                                    \
} while (0)

#define LOAD_INST(fn) PFN_##fn fn = (PFN_##fn)get_inst_proc(instance, #fn); \
    if (!fn) { fprintf(stderr, "[FAIL] Missing instance fn: %s\n", #fn); return 1; }

#define LOAD_DEV(fn) PFN_##fn fn = (PFN_##fn)vkGetDeviceProcAddr(device, #fn); \
    if (!fn) { fprintf(stderr, "[FAIL] Missing device fn: %s\n", #fn); return 1; }

int main(int argc, char **argv) {
    const char *icd_path = (argc > 1) ? argv[1] : "./libvulkan_kosmickrisp.dylib";
    printf("=== KosmicKrisp iOS Smoke Test ===\n");
    printf("[1/4] Loading ICD: %s\n", icd_path);

    void *lib = dlopen(icd_path, RTLD_NOW | RTLD_LOCAL);
    if (!lib) {
        fprintf(stderr, "[FAIL] dlopen failed: %s\n", dlerror());
        return 1;
    }

    PFN_vkGetInstanceProcAddr get_inst_proc =
        (PFN_vkGetInstanceProcAddr)dlsym(lib, "vk_icdGetInstanceProcAddr");
    if (!get_inst_proc) {
        get_inst_proc = (PFN_vkGetInstanceProcAddr)dlsym(lib, "vkGetInstanceProcAddr");
    }
    if (!get_inst_proc) {
        fprintf(stderr, "[FAIL] vk_icdGetInstanceProcAddr not found\n");
        return 1;
    }

    PFN_vkCreateInstance vkCreateInstance =
        (PFN_vkCreateInstance)get_inst_proc(VK_NULL_HANDLE, "vkCreateInstance");
    if (!vkCreateInstance) {
        fprintf(stderr, "[FAIL] vkCreateInstance not found\n");
        return 1;
    }

    VkApplicationInfo app_info = {
        .sType = VK_STRUCTURE_TYPE_APPLICATION_INFO,
        .pApplicationName = "KosmicKrispSmokeTest",
        .applicationVersion = VK_MAKE_VERSION(1, 0, 0),
        .apiVersion = VK_API_VERSION_1_2,
    };
    VkInstanceCreateInfo inst_ci = {
        .sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,
        .pApplicationInfo = &app_info,
    };

    VkInstance instance = VK_NULL_HANDLE;
    CHECK_VK(vkCreateInstance(&inst_ci, NULL, &instance), "vkCreateInstance");
    printf("[PASS] Step 1: vkCreateInstance succeeded\n");

    LOAD_INST(vkDestroyInstance);
    LOAD_INST(vkEnumeratePhysicalDevices);
    LOAD_INST(vkGetPhysicalDeviceProperties);
    LOAD_INST(vkGetPhysicalDeviceQueueFamilyProperties);
    LOAD_INST(vkGetPhysicalDeviceMemoryProperties);
    LOAD_INST(vkCreateDevice);
    LOAD_INST(vkGetDeviceProcAddr);

    printf("[2/4] Enumerating Physical Devices...\n");
    uint32_t dev_count = 0;
    CHECK_VK(vkEnumeratePhysicalDevices(instance, &dev_count, NULL), "vkEnumeratePhysicalDevices(count)");
    if (dev_count == 0) {
        fprintf(stderr, "[FAIL] 0 Vulkan physical devices found!\n");
        return 1;
    }
    VkPhysicalDevice phys_devs[8];
    if (dev_count > 8) dev_count = 8;
    CHECK_VK(vkEnumeratePhysicalDevices(instance, &dev_count, phys_devs), "vkEnumeratePhysicalDevices");

    VkPhysicalDevice phys = phys_devs[0];
    VkPhysicalDeviceProperties props;
    vkGetPhysicalDeviceProperties(phys, &props);
    printf("[PASS] Step 2: Found %u GPU(s)\n", dev_count);
    printf("       GPU Name   : %s\n", props.deviceName);
    printf("       API Version: %u.%u.%u\n",
           VK_API_VERSION_MAJOR(props.apiVersion),
           VK_API_VERSION_MINOR(props.apiVersion),
           VK_API_VERSION_PATCH(props.apiVersion));
    printf("       Vendor/Dev : 0x%04x / 0x%04x\n", props.vendorID, props.deviceID);

    uint32_t qf_count = 0;
    vkGetPhysicalDeviceQueueFamilyProperties(phys, &qf_count, NULL);
    VkQueueFamilyProperties *qfs = calloc(qf_count, sizeof(VkQueueFamilyProperties));
    vkGetPhysicalDeviceQueueFamilyProperties(phys, &qf_count, qfs);
    uint32_t compute_qf = UINT32_MAX;
    for (uint32_t i = 0; i < qf_count; ++i) {
        if (qfs[i].queueFlags & VK_QUEUE_COMPUTE_BIT) {
            compute_qf = i;
            break;
        }
    }
    free(qfs);
    if (compute_qf == UINT32_MAX) {
        fprintf(stderr, "[FAIL] No compute queue family found\n");
        return 1;
    }

    printf("[3/4] Creating VkDevice & Host-Visible Storage Buffer...\n");
    float prio = 1.0f;
    VkDeviceQueueCreateInfo q_ci = {
        .sType = VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,
        .queueFamilyIndex = compute_qf,
        .queueCount = 1,
        .pQueuePriorities = &prio,
    };
    VkDeviceCreateInfo dev_ci = {
        .sType = VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,
        .queueCreateInfoCount = 1,
        .pQueueCreateInfos = &q_ci,
    };
    VkDevice device = VK_NULL_HANDLE;
    CHECK_VK(vkCreateDevice(phys, &dev_ci, NULL, &device), "vkCreateDevice");

    LOAD_DEV(vkDestroyDevice);
    LOAD_DEV(vkGetDeviceQueue);
    LOAD_DEV(vkCreateBuffer);
    LOAD_DEV(vkDestroyBuffer);
    LOAD_DEV(vkGetBufferMemoryRequirements);
    LOAD_DEV(vkAllocateMemory);
    LOAD_DEV(vkFreeMemory);
    LOAD_DEV(vkBindBufferMemory);
    LOAD_DEV(vkMapMemory);
    LOAD_DEV(vkUnmapMemory);
    LOAD_DEV(vkCreateShaderModule);
    LOAD_DEV(vkDestroyShaderModule);
    LOAD_DEV(vkCreateDescriptorSetLayout);
    LOAD_DEV(vkDestroyDescriptorSetLayout);
    LOAD_DEV(vkCreatePipelineLayout);
    LOAD_DEV(vkDestroyPipelineLayout);
    LOAD_DEV(vkCreateComputePipelines);
    LOAD_DEV(vkDestroyPipeline);
    LOAD_DEV(vkCreateDescriptorPool);
    LOAD_DEV(vkDestroyDescriptorPool);
    LOAD_DEV(vkAllocateDescriptorSets);
    LOAD_DEV(vkUpdateDescriptorSets);
    LOAD_DEV(vkCreateCommandPool);
    LOAD_DEV(vkDestroyCommandPool);
    LOAD_DEV(vkAllocateCommandBuffers);
    LOAD_DEV(vkBeginCommandBuffer);
    LOAD_DEV(vkEndCommandBuffer);
    LOAD_DEV(vkCmdBindPipeline);
    LOAD_DEV(vkCmdBindDescriptorSets);
    LOAD_DEV(vkCmdDispatch);
    LOAD_DEV(vkCreateFence);
    LOAD_DEV(vkDestroyFence);
    LOAD_DEV(vkWaitForFences);
    LOAD_DEV(vkQueueSubmit);

    VkQueue queue = VK_NULL_HANDLE;
    vkGetDeviceQueue(device, compute_qf, 0, &queue);

    VkBufferCreateInfo buf_ci = {
        .sType = VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,
        .size = 256,
        .usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT,
        .sharingMode = VK_SHARING_MODE_EXCLUSIVE,
    };
    VkBuffer buffer = VK_NULL_HANDLE;
    CHECK_VK(vkCreateBuffer(device, &buf_ci, NULL, &buffer), "vkCreateBuffer");

    VkMemoryRequirements mem_req;
    vkGetBufferMemoryRequirements(device, buffer, &mem_req);

    VkPhysicalDeviceMemoryProperties mem_props;
    vkGetPhysicalDeviceMemoryProperties(phys, &mem_props);
    uint32_t mem_type = UINT32_MAX;
    VkMemoryPropertyFlags want = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
    for (uint32_t i = 0; i < mem_props.memoryTypeCount; ++i) {
        if ((mem_req.memoryTypeBits & (1u << i)) &&
            (mem_props.memoryTypes[i].propertyFlags & want) == want) {
            mem_type = i;
            break;
        }
    }
    if (mem_type == UINT32_MAX) {
        fprintf(stderr, "[FAIL] No HOST_VISIBLE|HOST_COHERENT memory type\n");
        return 1;
    }

    VkMemoryAllocateInfo alloc_info = {
        .sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,
        .allocationSize = mem_req.size,
        .memoryTypeIndex = mem_type,
    };
    VkDeviceMemory mem = VK_NULL_HANDLE;
    CHECK_VK(vkAllocateMemory(device, &alloc_info, NULL, &mem), "vkAllocateMemory");
    CHECK_VK(vkBindBufferMemory(device, buffer, mem, 0), "vkBindBufferMemory");

    uint32_t *mapped = NULL;
    CHECK_VK(vkMapMemory(device, mem, 0, 256, 0, (void **)&mapped), "vkMapMemory");
    mapped[0] = 1; mapped[1] = 2; mapped[2] = 3; mapped[3] = 4;
    printf("[PASS] Step 3: VkDevice + Storage Buffer ready (input: 1, 2, 3, 4)\n");

    printf("[4/4] Building Compute Pipeline & Dispatching on GPU...\n");
    uint32_t *spv_aligned = malloc(add_comp_spv_len);
    memcpy(spv_aligned, add_comp_spv, add_comp_spv_len);
    VkShaderModuleCreateInfo sm_ci = {
        .sType = VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,
        .codeSize = add_comp_spv_len,
        .pCode = spv_aligned,
    };
    VkShaderModule sm = VK_NULL_HANDLE;
    CHECK_VK(vkCreateShaderModule(device, &sm_ci, NULL, &sm), "vkCreateShaderModule");
    free(spv_aligned);

    VkDescriptorSetLayoutBinding dsl_bind = {
        .binding = 0,
        .descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,
        .descriptorCount = 1,
        .stageFlags = VK_SHADER_STAGE_COMPUTE_BIT,
    };
    VkDescriptorSetLayoutCreateInfo dsl_ci = {
        .sType = VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO,
        .bindingCount = 1,
        .pBindings = &dsl_bind,
    };
    VkDescriptorSetLayout dsl = VK_NULL_HANDLE;
    CHECK_VK(vkCreateDescriptorSetLayout(device, &dsl_ci, NULL, &dsl), "vkCreateDescriptorSetLayout");

    VkPipelineLayoutCreateInfo pl_ci = {
        .sType = VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,
        .setLayoutCount = 1,
        .pSetLayouts = &dsl,
    };
    VkPipelineLayout pl = VK_NULL_HANDLE;
    CHECK_VK(vkCreatePipelineLayout(device, &pl_ci, NULL, &pl), "vkCreatePipelineLayout");

    VkComputePipelineCreateInfo cp_ci = {
        .sType = VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO,
        .stage = {
            .sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,
            .stage = VK_SHADER_STAGE_COMPUTE_BIT,
            .module = sm,
            .pName = "main",
        },
        .layout = pl,
    };
    VkPipeline pipe = VK_NULL_HANDLE;
    CHECK_VK(vkCreateComputePipelines(device, VK_NULL_HANDLE, 1, &cp_ci, NULL, &pipe), "vkCreateComputePipelines");

    VkDescriptorPoolSize dp_size = { .type = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, .descriptorCount = 1 };
    VkDescriptorPoolCreateInfo dp_ci = {
        .sType = VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO,
        .maxSets = 1,
        .poolSizeCount = 1,
        .pPoolSizes = &dp_size,
    };
    VkDescriptorPool dp = VK_NULL_HANDLE;
    CHECK_VK(vkCreateDescriptorPool(device, &dp_ci, NULL, &dp), "vkCreateDescriptorPool");

    VkDescriptorSetAllocateInfo ds_ai = {
        .sType = VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO,
        .descriptorPool = dp,
        .descriptorSetCount = 1,
        .pSetLayouts = &dsl,
    };
    VkDescriptorSet ds = VK_NULL_HANDLE;
    CHECK_VK(vkAllocateDescriptorSets(device, &ds_ai, &ds), "vkAllocateDescriptorSets");

    VkDescriptorBufferInfo dbi = { .buffer = buffer, .offset = 0, .range = 256 };
    VkWriteDescriptorSet wds = {
        .sType = VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,
        .dstSet = ds,
        .dstBinding = 0,
        .descriptorCount = 1,
        .descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,
        .pBufferInfo = &dbi,
    };
    vkUpdateDescriptorSets(device, 1, &wds, 0, NULL);

    VkCommandPoolCreateInfo cmdp_ci = {
        .sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,
        .queueFamilyIndex = compute_qf,
    };
    VkCommandPool cmdp = VK_NULL_HANDLE;
    CHECK_VK(vkCreateCommandPool(device, &cmdp_ci, NULL, &cmdp), "vkCreateCommandPool");

    VkCommandBufferAllocateInfo cmdb_ai = {
        .sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,
        .commandPool = cmdp,
        .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY,
        .commandBufferCount = 1,
    };
    VkCommandBuffer cmd = VK_NULL_HANDLE;
    CHECK_VK(vkAllocateCommandBuffers(device, &cmdb_ai, &cmd), "vkAllocateCommandBuffers");

    VkCommandBufferBeginInfo bi = {
        .sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO,
        .flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT,
    };
    CHECK_VK(vkBeginCommandBuffer(cmd, &bi), "vkBeginCommandBuffer");
    vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, pipe);
    vkCmdBindDescriptorSets(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, pl, 0, 1, &ds, 0, NULL);
    vkCmdDispatch(cmd, 1, 1, 1);
    CHECK_VK(vkEndCommandBuffer(cmd), "vkEndCommandBuffer");

    VkFenceCreateInfo f_ci = { .sType = VK_STRUCTURE_TYPE_FENCE_CREATE_INFO };
    VkFence fence = VK_NULL_HANDLE;
    CHECK_VK(vkCreateFence(device, &f_ci, NULL, &fence), "vkCreateFence");

    VkSubmitInfo sub = {
        .sType = VK_STRUCTURE_TYPE_SUBMIT_INFO,
        .commandBufferCount = 1,
        .pCommandBuffers = &cmd,
    };
    CHECK_VK(vkQueueSubmit(queue, 1, &sub, fence), "vkQueueSubmit");
    CHECK_VK(vkWaitForFences(device, 1, &fence, VK_TRUE, 5000000000ULL), "vkWaitForFences");

    printf("       GPU Output : %u, %u, %u, %u (expected: 17, 27, 37, 47)\n",
           mapped[0], mapped[1], mapped[2], mapped[3]);

    int ok = (mapped[0] == 17 && mapped[1] == 27 && mapped[2] == 37 && mapped[3] == 47);
    if (ok) {
        printf("[PASS] Step 4: ALL CHECKS PASSED ON REAL iOS GPU!\n");
    } else {
        fprintf(stderr, "[FAIL] Step 4: Output mismatch!\n");
    }

    vkDestroyFence(device, fence, NULL);
    vkDestroyCommandPool(device, cmdp, NULL);
    vkDestroyDescriptorPool(device, dp, NULL);
    vkDestroyPipeline(device, pipe, NULL);
    vkDestroyPipelineLayout(device, pl, NULL);
    vkDestroyDescriptorSetLayout(device, dsl, NULL);
    vkDestroyShaderModule(device, sm, NULL);
    vkUnmapMemory(device, mem);
    vkDestroyBuffer(device, buffer, NULL);
    vkFreeMemory(device, mem, NULL);
    vkDestroyDevice(device, NULL);
    vkDestroyInstance(instance, NULL);
    dlclose(lib);
    return ok ? 0 : 1;
}