"""Compare the guided and stock AMD FP32 EASU/RCAS shaders on identical 720p inputs.

Run on the build host with NumPy, PyOpenGL, EGL/Mesa and the patched Gamescope
source checkout. The input guide uses the same independent integer reference
validated against the hardware by test-fsr.py.
"""
import argparse
import ctypes
import importlib.util
import os
from pathlib import Path

import numpy as np

os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
os.environ.setdefault("EGL_PLATFORM", "surfaceless")
from OpenGL import EGL, GL
from OpenGL.GL.shaders import compileProgram, compileShader


def make_context():
    display = EGL.eglGetDisplay(EGL.EGL_DEFAULT_DISPLAY)
    EGL.eglInitialize(display, None, None)
    EGL.eglBindAPI(EGL.EGL_OPENGL_API)
    configs = (EGL.EGLConfig * 1)()
    count = EGL.EGLint()
    options = [EGL.EGL_SURFACE_TYPE, EGL.EGL_PBUFFER_BIT, EGL.EGL_RENDERABLE_TYPE, EGL.EGL_OPENGL_BIT, EGL.EGL_NONE]
    EGL.eglChooseConfig(display, options, configs, 1, ctypes.byref(count))
    context = EGL.eglCreateContext(display, configs[0], EGL.EGL_NO_CONTEXT, None)
    EGL.eglMakeCurrent(display, EGL.EGL_NO_SURFACE, EGL.EGL_NO_SURFACE, context)
    return display, context


def texture(unit, extent, internal, data_type, data=None):
    name = GL.glGenTextures(1)
    GL.glActiveTexture(GL.GL_TEXTURE0 + unit)
    GL.glBindTexture(GL.GL_TEXTURE_2D, name)
    for parameter in (GL.GL_TEXTURE_WRAP_S, GL.GL_TEXTURE_WRAP_T):
        GL.glTexParameteri(GL.GL_TEXTURE_2D, parameter, GL.GL_CLAMP_TO_EDGE)
    for parameter in (GL.GL_TEXTURE_MIN_FILTER, GL.GL_TEXTURE_MAG_FILTER):
        GL.glTexParameteri(GL.GL_TEXTURE_2D, parameter, GL.GL_NEAREST)
    GL.glTexStorage2D(GL.GL_TEXTURE_2D, 1, internal, *extent)
    if data is not None:
        GL.glTexSubImage2D(GL.GL_TEXTURE_2D, 0, 0, 0, *extent, GL.GL_RGBA, data_type, data)
    return name


def program(algorithm, headers):
    common = """#version 450
layout(local_size_x=16,local_size_y=16) in;
layout(binding=0) uniform sampler2D s_samplers[2];
layout(rgba8,binding=0) uniform writeonly image2D dst;
"""
    a = (headers / "ffx_a.h").read_text()
    fsr = (headers / "ffx_fsr1.h").read_text()
    if algorithm == "rcas":
        body = """#define A_GPU 1
#define A_GLSL 1
#include "ffx_a.h"
#define FSR_RCAS_F 1
vec4 FsrRcasLoadF(ivec2 p){return texelFetch(s_samplers[0],clamp(p,ivec2(0),textureSize(s_samplers[0],0)-1),0);}
void FsrRcasInputF(inout float r,inout float g,inout float b){}
#include "ffx_fsr1.h"
void main(){uvec2 p=gl_GlobalInvocationID.xy;vec3 v;uvec4 c;FsrRcasCon(c,0.5);
FsrRcasF(v.r,v.g,v.b,p,c);imageStore(dst,ivec2(p),vec4(v,1));}"""
    else:
        entry = (headers / algorithm).read_text()
        guided = '#include "air1s_easu.glsl"' in entry
        text = (headers / "air1s_easu.glsl").read_text() if guided else entry
        common = common.replace("local_size_x=16,local_size_y=16", "local_size_x=64")
        body = ("#define AIR1S_TILE 1\n" if "#define AIR1S_TILE" in entry else "")
        body += "uvec4 c1,c2,c3,c4;\n" + text[text.index("#define A_GPU"):]
        body = body.replace("void main()", "void easuGroup()") + """
void main(){
    FsrEasuCon(c1,c2,c3,c4,1280.,720.,1280.,720.,1920.,1080.);
    easuGroup();
}"""
    code = common + body.replace('#include "ffx_a.h"', a).replace('#include "ffx_fsr1.h"', fsr)
    return compileProgram(compileShader(code, GL.GL_COMPUTE_SHADER), validate=False)


def dispatch(shader, source, target):
    GL.glUseProgram(shader)
    GL.glActiveTexture(GL.GL_TEXTURE0)
    GL.glBindTexture(GL.GL_TEXTURE_2D, source)
    GL.glBindImageTexture(0, target, 0, False, 0, GL.GL_WRITE_ONLY, GL.GL_RGBA8)
    GL.glDispatchCompute(120, 68, 1)
    GL.glMemoryBarrier(GL.GL_ALL_BARRIER_BITS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gamescope_checkout", type=Path)
    headers = parser.parse_args().gamescope_checkout / "src/shaders"
    spec = importlib.util.spec_from_file_location("edges", Path(__file__).with_name("test-fsr.py"))
    edges = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(edges)
    display, context = make_context()
    programs = [program(name, headers) for name in ("cs_easu.comp", "cs_easu_guided.comp", "cs_easu_guided_tile.comp", "rcas")]
    size = (1920, 1080)
    tmp, result = [texture(2, size, GL.GL_RGBA8, GL.GL_UNSIGNED_BYTE) for _ in range(2)]
    rng = np.random.default_rng(37)
    y, x = np.indices((720, 1280))
    graphic = np.stack((x % 256, ((x + 3*y) % 51 < 25) * 255, (x//5 ^ y//5) % 2 * 255, x*0+255), axis=-1).astype(np.uint8)
    for name, image in (("random", rng.integers(0, 256, (720, 1280, 4), np.uint8)), ("edges and ramps", graphic)):
        src = texture(0, (1280, 720), GL.GL_RGBA8, GL.GL_UNSIGNED_BYTE, image)
        guide = texture(1, (1280, 720), GL.GL_RGBA16, GL.GL_UNSIGNED_SHORT, edges.reference(image))
        rgb = []
        for easu in programs[:-1]:
            dispatch(easu, src, tmp)
            dispatch(programs[-1], tmp, result)
            GL.glBindTexture(GL.GL_TEXTURE_2D, result)
            data = GL.glGetTexImage(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE)
            rgb.append(np.frombuffer(data, np.uint8).reshape(1080, 1920, 4)[:, :, :3].astype(np.int16))
        tiled_diff = abs(rgb[2] - rgb[1])
        print(f"{name}: tiled versus original guided FSR, {np.count_nonzero(tiled_diff)} differing channels, max {tiled_diff.max()}/255")
        if tiled_diff.max() > 1 or np.mean(tiled_diff == 0) < .9999:
            raise ValueError(f"{name}: tiled reconstruction changed the output")
        diff = abs(rgb[0] - rgb[1])
        print(f"{name}: {np.mean(diff == 0):.4%} identical RGB channels, mean absolute difference {diff.mean():.5f}/255, max {diff.max()}/255")
        # Emitting exact integer stencils and regrouping the four bilinear
        # weights can move an 8-bit result across a rounding boundary.
        if diff.max() > 3 or np.mean(diff == 0) < .99:
            raise ValueError(f"{name}: FSR output deviated from the FP32 reference")
        GL.glDeleteTextures([src, guide])
    EGL.eglTerminate(display)


if __name__ == "__main__":
    main()
