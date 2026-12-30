# SPDX-License-Identifier: MIT
"""Stage Win64 optional swapchain provider after all DXVK overlays."""
from pathlib import Path
import sys
from hev2_dxvk import ROOT, PIN, replace
import subprocess


def stage(root):
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()!=PIN:
        raise ValueError('Expected DXVK 2.6.1')
    src=root/'src/dxvk'
    h=src/'dxvk_presenter.h'
    cpp=src/'dxvk_presenter.cpp'
    exports=root/'src/d3d9/d3d9.def'
    header=replace(h.read_text(),'#include "../vulkan/vulkan_loader.h"',
                   '#include "../vulkan/vulkan_loader.h"\n#include "hev2_wsi.h"')
    header=replace(header,'    VkSwapchainKHR              m_swapchain',
                   '    ldb_wsi::Binding           m_ldbWsi;\n    VkSwapchainKHR              m_swapchain')
    code=replace(cpp.read_text(),'#include "dxvk_presenter.h"',
                 '#include "dxvk_presenter.h"\n#include "hev2_wsi_exports.inc"')
    for native,method,count in [('CreateSwapchain','create',1),('GetSwapchainImages','getImages',2),
                                ('AcquireNextImage','acquire',3),('QueuePresent','present',1),
                                ('DestroySwapchain','destroy',1)]:
        attr='m_vkd->vk'+native+'KHR'
        if code.count(attr+'(')!=count:
            raise ValueError('Changed Presenter call sites: '+attr)
        code=code.replace(attr+'(', 'm_ldbWsi.'+method+'('+attr+',')
    defs=exports.read_text()
    if 'LdbHev2RegisterWsiV2' in defs or 'EXPORTS' not in defs:
        raise ValueError('Invalid export list')
    files={h:header,cpp:code,exports:defs.rstrip()+'\n  LdbHev2RegisterWsiV2\n  LdbHev2ReleaseWsiV2\n'}
    for name in ('sdk/v2/ldb_wsi.h','backend/hev2_wsi.h','backend/hev2_wsi_exports.inc'):
        path=ROOT/'plugins'/name
        files[src/path.name]=path.read_text()
    for path,data in files.items():
        path.write_bytes(data.encode('utf-8'))


if __name__=='__main__':
    stage(Path(sys.argv[1]))
