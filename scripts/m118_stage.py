# SPDX-License-Identifier: MIT
"""M118: keep wire submission and device serialization intact."""
from m105_stage_resource_capacity import swap


def install(util, patch):
    client = util.parent/'client'
    anchor = '  ldb_state_dedup::Known<caps::MaxStreams, caps::MaxFloatConstantsVS> m_stateDedup;'
    patch(client/'d3d9_device_base.h', lambda s: swap(s, anchor, anchor+'\n  bool m_fast118 = false;'))
    patch(client/'d3d9_device.cpp', device)


def device(s):
    anchor = '  m_stateDedup.indicesEnabled ='
    s = swap(s, anchor, '''  m_fast118 = Config::getOption<bool>("client.m118Fast", false);
  Logger::info(m_fast118 ? "M118_CLIENT fast=1" : "M118_CLIENT fast=0");
'''+anchor)
    for slot, obj in [('vertexDecl','VtxDecl'), ('vertexShader','VertexShader'),
                      ('pixelShader','PixelShader'), ('streams[StreamNumber]','StreamData'),
                      ('indices','IndexData')]:
        line = f'm_state.{slot} = MakeD3DAutoPtr(pLss{obj});'
        s = swap(s, line, f'if (!m_fast118 || *m_state.{slot} != static_cast<D3DRefCounted*>(pLss{obj})) {{ {line} }}')
    a = s.index('>::SetTexture(')
    b = s.index('WAIT_FOR_OPTIONAL_SERVER_RESPONSE("SetTexture()', a)
    t = s[a:b]
    t = swap(t,'switch (pTexture->GetType()) {','''type = pTexture->GetType();
      switch (type) {''')
    t = swap(t,'      type = pTexture->GetType();','      if (!m_fast118) type = pTexture->GetType();',2)
    t = t.replace('if (!m_fast118) type =','type =',1)
    t = swap(t,'    if (pTexture != nullptr) {','''    bool reuse118 = false;
    const bool compare118 = m_fast118 && !m_stateRecording && !l4d2_data::enabled.load(std::memory_order_relaxed);
    if (pTexture != nullptr) {''')
    for obj in ('Texture','CubeTexture','VolumeTexture'):
        line = f'objectRef = MakeD3DAutoPtr(pLss{obj});'
        t = swap(t,line,f'''reuse118 = compare118 && *m_state.textures[idx] == static_cast<D3DRefCounted*>(pLss{obj});
        if (!reuse118) {line}''')
    t = swap(t,'m_state.textures[idx] = std::move(objectRef);','if (!reuse118) m_state.textures[idx] = std::move(objectRef);')
    s = s[:a]+t+s[b:]
    # Ordinary full hardware spans only. Keep clipping and state blocks generic.
    for shader in ('Vertex', 'Pixel'):
        a = s.index('>::Set'+shader+'ShaderConstantF(')
        b = s.index('WAIT_FOR_OPTIONAL_SERVER_RESPONSE',a)
        t = s[a:b]
        pos = t.index('    hresult =')
        end = t.index(';',pos)+1
        bank = shader.lower()+'Constants'
        t = t[:pos]+f'''    const auto limit118 = BaseDirect3DDevice9Ex_LSS::ShaderConstants::getHardwareRegCount<ShaderType::{shader}, ConstantType::Float>();
    if (m_fast118 && !m_stateRecording && !l4d2_data::enabled.load(std::memory_order_relaxed)
        && Vector4fCount && StartRegister < limit118 && Vector4fCount <= limit118 - StartRegister) {{
      auto* dst118 = m_state.{bank}.fConsts[StartRegister].data;
      const size_t bytes118 = size_t(Vector4fCount) * 4 * sizeof(float);
      if (Vector4fCount == 1) std::memcpy(dst118, pConstantData, 16);
      else std::memcpy(dst118, pConstantData, bytes118);
      hresult = D3D_OK;
    }} else {{
  '''+t[pos:end]+'''
    }'''+t[end:]
        s = s[:a]+t+s[b:]
    return s
