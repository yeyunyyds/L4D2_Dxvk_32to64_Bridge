# SPDX-License-Identifier: MIT
"""Insert the HEV2 secondary graphics pass after the bounded output overlay."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def stage(root):
    folder = Path(root) / 'src/d3d9'
    unit = folder / 'd3d9_swapchain.cpp'
    exports = folder / 'd3d9.def'
    code = unit.read_text()
    defs = exports.read_text()
    head = 'namespace dxvk {'
    anchor = '        auto contextObjects = ctx->beginExternalRendering();\n\n        cBlitter->present(contextObjects,'
    if (code.count(head) != 1 or code.count(anchor) != 1 or
            'LdbHev2PresentBatchV2' not in defs or 'LdbHev2RegisterPassV2' in defs):
        raise ValueError('Unexpected DXVK 2.6.1 HEV2 output stage or duplicate pass overlay')
    code = code.replace(head, '#include "hev2_pass.inc"\n' + head)
    capture='cFrameId        = m_wctx->frameId,'
    if code.count(capture)!=1:
        raise ValueError('Unexpected output identity capture')
    code=code.replace(capture,'cOrigin = hev2pass::currentOrigin, '+capture)
    code = code.replace(anchor, anchor.replace('\n\n', '''
        hev2pass::insert(cDevice.ptr(), contextObjects.cmd.ptr(), cSrcView->image(), cFrameId, nullptr, 0, LDB_PASS_FINAL, 0, cOrigin, cDstView->image()->handle());

'''))
    for name in ('backend/hev2_pass.inc', 'sdk/v2/ldb_pass.h'):
        src = ROOT / 'plugins' / name
        (folder / src.name).write_bytes(src.read_bytes())
    unit.write_text(code)
    exports.write_text(defs.rstrip() + '\n  LdbHev2SetOriginV2\n  LdbHev2RegisterPassV2\n  LdbHev2ReleasePassV2\n')


if __name__ == '__main__':
    stage(sys.argv[1])
