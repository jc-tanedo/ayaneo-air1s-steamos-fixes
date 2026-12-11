#include <stdint.h>

using pixels = uint32_t __attribute__((vector_size(64)));

// AIE2 loads/stores one 16-pixel vector per operand. Two 720p pixels become
// three display pixels, with the same selection as INTER_NEAREST.
static inline void expand(const pixels *__restrict src, pixels *__restrict out,
                          pixels *__restrict duplicate) {
    for (int i = 0; i < 40; ++i) {
        pixels a = src[2*i], b = src[2*i+1];
        pixels x = __builtin_shufflevector(a,b,0,0,1,2,2,3,4,4,5,6,6,7,8,8,9,10);
        pixels y = __builtin_shufflevector(a,b,10,11,12,12,13,14,14,15,16,16,17,18,18,19,20,20);
        pixels z = __builtin_shufflevector(a,b,21,22,22,23,24,24,25,26,26,27,28,28,29,30,30,31);
        out[3*i] = x;
        out[3*i+1] = y;
        out[3*i+2] = z;
        if (duplicate) {
            duplicate[3*i] = x;
            duplicate[3*i+1] = y;
            duplicate[3*i+2] = z;
        }
    }
}

extern "C" void scale_pair(const uint32_t *__restrict input, uint32_t *__restrict output) {
    auto src = reinterpret_cast<const pixels *>(input);
    auto out = reinterpret_cast<pixels *>(output);
    expand(src, out, out + 120);
    expand(src + 80, out + 240, nullptr);
}
