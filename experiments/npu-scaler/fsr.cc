// Phoenix AIE2 implementation of the plus-shaped luma stencil in AMD FSR 1 EASU.
// The integer scale is 510 times AMD's approximate luma. R and B have equal weights.
#include <stdint.h>
#include <aiev2intrin.h>

using pixels = v16uint32;
using lanes = v16int32;
static inline lanes luma(pixels rgba) {
    pixels green = shift_bytes(rgba, rgba, 1u) & 255;
    return (lanes)((rgba & 255) + green + green + (shift_bytes(rgba, rgba, 2u) & 255));
}

static inline lanes magnitude(lanes a, lanes b) {
    return max(max(a, -a), max(b, -b));
}

extern "C" void edge_row(const pixels *above, const pixels *center, const pixels *below,
                         pixels *__restrict out) {
    lanes c = luma(center[0]);
    lanes prev = (lanes)broadcast_to_v16int32(c[0]);
    for (int i = 0; i < 80; ++i) {
        lanes next = i == 79 ? broadcast_to_v16int32(c[15]) : luma(center[i + 1]);
        lanes l = __builtin_shufflevector(prev,c,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30);
        lanes r = __builtin_shufflevector(c,next,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16);
        lanes t = luma(above[i]), b = luma(below[i]);
        pixels direction = (pixels)(r - l + 1020) | shift_bytes((pixels)(b-t+1020), (pixels)(b-t+1020), 62u);
        pixels strength = (pixels)magnitude(r-c,c-l) | shift_bytes((pixels)magnitude(b-c,c-t), (pixels)magnitude(b-c,c-t), 62u);
        out[2*i] = __builtin_shufflevector(direction,strength,0,16,1,17,2,18,3,19,4,20,5,21,6,22,7,23);
        out[2*i+1] = __builtin_shufflevector(direction,strength,8,24,9,25,10,26,11,27,12,28,13,29,14,30,15,31);
        prev = c;
        c = next;
    }
}
