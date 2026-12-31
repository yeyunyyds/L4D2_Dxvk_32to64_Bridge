# SPDX-License-Identifier: MIT
"""Instrument the pinned D3D9 frontend after DirectSpan staging."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def stage(root):
    folder = Path(root) / 'src/d3d9'
    unit = folder / 'd3d9_device.cpp'
    exports = folder / 'd3d9.def'
    code = unit.read_text()
    defs = exports.read_text()
    if code.count('namespace dxvk {') != 1 or 'hev2_render.inc' in code:
        raise ValueError('Unexpected or duplicate HEV2 render stage')
    code = code.replace('namespace dxvk {', '#include "hev2_render.inc"\nnamespace dxvk {')
    code = code.replace('namespace dxvk {', """namespace dxvk {
  namespace hev2pass {
    uint64_t selectDraw(DxvkDevice*,uint64_t);
    void drawBoundary(DxvkDevice*,DxvkContext*,uint64_t,uint64_t,bool);
  }""",1)
    methods = dict(BeginScene='BEGIN', EndScene='END', SetRenderTarget='TARGET',
                   SetDepthStencilSurface='DEPTH', Clear='CLEAR', StretchRect='STRETCH',
                   DrawPrimitive='DRAW', DrawIndexedPrimitive='INDEXED',
                   DrawPrimitiveUP='UP', DrawIndexedPrimitiveUP='INDEXED_UP')
    for method, kind in methods.items():
        # Public and batched draws converge here under the existing device lock.
        shared = kind in ('DRAW','INDEXED')
        key = ('HRESULT D3D9DeviceEx::C50' + method + 'Unlocked(' if shared else
               'HRESULT STDMETHODCALLTYPE D3D9DeviceEx::' + method + '(')
        if code.count(key) != 1:
            raise ValueError(method)
        start = code.index(key)
        end = code.index('\n  }', start)
        lock = ') {' if shared else 'D3D9DeviceLock lock = LockDevice();'
        pos = code.index(lock, start, end) + len(lock)
        args = dict(TARGET='RenderTargetIndex,nullptr,pRenderTarget',
                    DEPTH='0,nullptr,pNewZStencil',
                    STRETCH='0,pSourceSurface,pDestSurface').get(kind,'0,nullptr,nullptr')
        body = code[pos:end]
        arg = 'uint64_t'
        if shared or kind in ('UP','INDEXED_UP'):
            if body.count('EmitCs([this,') != 1 or body.count('(1u, &draw);') != 1:
                raise ValueError('Unsupported draw recording: ' + method)
            arg += ' hev2Operation'
            body = body.replace('EmitCs([this,','EmitCs([this, hev2Operation, hev2Selected = hev2Operation ? hev2pass::selectDraw(m_dxvkDevice.ptr(),hev2Operation) : 0,')
            draw = 'ctx->draw' + ('Indexed' if 'INDEXED' in kind else '') + '(1u, &draw);'
            if body.count(draw)!=1:
                raise ValueError(draw)
            hook = 'if (unlikely(hev2Selected != 0)) hev2pass::drawBoundary(m_dxvkDevice.ptr(),ctx,hev2Operation,hev2Selected,'
            body = body.replace(draw,hook+'false);\n      '+draw[:-2]+', hev2Operation);\n      '+hook+'true);')
        wrap = f'\n    return hev2render::invoke(this,m_state,LDB_R_{kind},{args},[&]({arg}) -> HRESULT {{'
        code = code[:pos] + wrap + body + '\n    });' + code[end:]
    start = code.index('auto EmitResolveCS =')
    end = code.index('\n    };', start)
    pos = code.index('EmitCs([', start, end)
    code = code[:pos] + '''hev2render::invoke(this,m_state,LDB_R_RESOLVE,intermediate,pSourceSurface,
        intermediate ? nullptr : pDestSurface,[&](uint64_t) -> HRESULT {
      ''' + code[pos:end] + '\n      return D3D_OK;\n      });' + code[end:]
    for name in ('backend/hev2_render.inc','sdk/v2/ldb_render.h'):
        src = ROOT / 'plugins' / name
        (folder / src.name).write_bytes(src.read_bytes())
    unit.write_text(code)
    exports.write_text(defs.rstrip() + '\n  LdbHev2RegisterRenderV2\n  LdbHev2ReleaseRenderV2\n')


if __name__ == '__main__':
    stage(sys.argv[1])
