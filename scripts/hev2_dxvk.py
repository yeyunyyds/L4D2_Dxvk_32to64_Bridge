# SPDX-License-Identifier: MIT
"""Stage the optional HEV2 device exports on DXVK v2.6.1 x64 after LDB overlays."""
from pathlib import Path
import argparse
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PIN = '2b1a284f8453baa2bd193709b67e5183074c74ba'


def replace(s, before, after):
    if s.count(before) != 1:
        raise ValueError(f'DXVK source mismatch or already staged: {before}')
    return s.replace(before, after)


def stage(root):
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip() != PIN:
        raise ValueError('Requires DXVK 2.6.1 at ' + PIN)
    src = root / 'src/dxvk'
    adapter = src / 'dxvk_adapter.cpp'
    device = src / 'dxvk_device.cpp'
    exports = root / 'src/d3d9/d3d9.def'
    a = replace(adapter.read_text(), '#include "dxvk_instance.h"', '''#include "dxvk_instance.h"
#include "hev2_device.h"
#include "hev2_exports.inc"
static_assert(sizeof(void*)==8, "HEV2 requires x64");''')
    a = replace(a, '    VkResult vr = m_vki->vkCreateDevice(m_handle, &info, nullptr, &device);', '''    ldb_device::Plan hev2(info, m_queueFamilies,
      [&](const char* name) { return m_deviceExtensions.supports(name); },
      enabledFeatures.vk12.timelineSemaphore != 0);
    VkResult vr = m_vki->vkCreateDevice(m_handle, hev2.changed ? &hev2.candidate : &info, nullptr, &device);
    if (vr != VK_SUCCESS) {
      hev2.active = false;
      if (hev2.changed) {
        Logger::warn("HEV2: optional device requests failed, retrying native DXVK");
        vr = m_vki->vkCreateDevice(m_handle, &info, nullptr, &device);
      }
    }''')
    a = replace(a, '    return new DxvkDevice(instance, this, vkd, enabledFeatures, queues, DxvkQueueCallback());', '''    Rc<DxvkDevice> result = new DxvkDevice(instance, this, vkd, enabledFeatures, queues, DxvkQueueCallback());
    hev2.publish(device, [&](uint32_t family, uint32_t index) {
      return getDeviceQueue(vkd, family, index).queueHandle;
    });
    return result;''')
    d = replace(device.read_text(), '#include "dxvk_device.h"', '#include "dxvk_device.h"\n#include "hev2_device.h"')
    d = replace(d, '    this->waitForIdle();', '    ldb_device::retire(m_vkd->device());\n    this->waitForIdle();')
    e = exports.read_text()
    if 'LdbHev2' in e or 'EXPORTS' not in e:
        raise ValueError('Invalid DXVK exports')
    files = {adapter: a, device: d, exports: e.rstrip() + '\n  LdbHev2RequestDeviceV2\n  LdbHev2QueryDeviceV2\n'}
    for path in ('backend/hev2_device.h', 'backend/hev2_exports.inc', 'sdk/v2/ldb_device.h'):
        header = ROOT / 'plugins' / path
        files[src / header.name] = header.read_text()
    for path, text in files.items():
        path.write_bytes(text.encode('utf-8'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    stage(parser.parse_args().source.resolve())
