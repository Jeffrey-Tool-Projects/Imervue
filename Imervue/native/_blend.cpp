// Blend modes: the Paint brush dab in every mode but "normal"
// (paint/brush_dab._composite_in_place with paint/blend_modes.blend_rgb) and
// the develop layer stack (image/layers._blend).
//
// Both NumPy references work in float32 on [0, 1] colours, a Python float
// constant meeting a float32 array staying float32, so each formula below
// repeats theirs operation for operation; the only library call is sqrt,
// which IEEE rounds exactly.

#include "_common.hpp"

#include <cmath>

namespace {

using imervue_native::for_each_pixel;
using imervue_native::parallel_rows;
using imervue_native::rgba_pair;
using imervue_native::RowView;
using imervue_native::View;

constexpr float kMaxByte = 255.0f;
constexpr float kTiny = 1e-6f;

// paint/blend_modes.BLEND_MODES, in its order.
enum Mode {
    kNormal, kMultiply, kScreen, kOverlay, kDarken, kLighten, kColorDodge, kColorBurn,
    kSoftLight, kHardLight, kLinearBurn, kLinearDodge, kModeCount,
};

// blend_modes._d_curve
inline float d_curve(float x) {
    return x <= 0.25f ? ((16.0f * x - 12.0f) * x + 4.0f) * x : std::sqrt(x);
}

// blend_modes.blend_rgb for one channel.
float blend_channel(float bg, float fg, int mode) {
    switch (mode) {
        case kMultiply:
            return bg * fg;
        case kScreen:
            return 1.0f - (1.0f - bg) * (1.0f - fg);
        case kOverlay:
            return bg <= 0.5f ? (2.0f * bg) * fg : 1.0f - (2.0f * (1.0f - bg)) * (1.0f - fg);
        case kDarken:
            return std::min(bg, fg);
        case kLighten:
            return std::max(bg, fg);
        case kColorDodge:
            return fg >= 1.0f ? 1.0f : std::min(1.0f, bg / std::max(1.0f - fg, kTiny));
        case kColorBurn:
            return fg <= 0.0f ? 0.0f : 1.0f - std::min(1.0f, (1.0f - bg) / std::max(fg, kTiny));
        case kSoftLight:
            return fg <= 0.5f ? bg - ((1.0f - 2.0f * fg) * bg) * (1.0f - bg)
                              : bg + (2.0f * fg - 1.0f) * (d_curve(bg) - bg);
        case kHardLight:
            return fg <= 0.5f ? (2.0f * bg) * fg : 1.0f - (2.0f * (1.0f - bg)) * (1.0f - fg);
        case kLinearBurn:
            return std::max((bg + fg) - 1.0f, 0.0f);
        case kLinearDodge:
            return std::min(bg + fg, 1.0f);
        default:
            return fg;
    }
}

// np.clip(v * 255, 0, 255).astype(np.uint8); NaN becomes 0 rather than an undefined cast.
inline std::uint8_t unit_to_byte(float v) {
    const float scaled = v * kMaxByte;
    if (!(scaled > 0.0f)) {
        return 0;
    }
    return static_cast<std::uint8_t>(scaled < kMaxByte ? scaled : kMaxByte);
}

// brush_blend(dst: uint8[h, w, 4] view (any row stride), alpha: float32[h, w], (r, g, b), mode)
// mode is the index of the blend mode in paint/blend_modes.BLEND_MODES.
PyObject* brush_blend(PyObject*, PyObject* args) {
    PyObject* dst_obj = nullptr;
    PyObject* alpha_obj = nullptr;
    int colour[3] = {};
    int mode = kNormal;
    if (!PyArg_ParseTuple(args, "OO(iii)i", &dst_obj, &alpha_obj, &colour[0], &colour[1],
                          &colour[2], &mode)) {
        return nullptr;
    }
    if (mode < 0 || mode >= kModeCount) {
        PyErr_SetString(PyExc_ValueError, "unknown blend mode");
        return nullptr;
    }
    RowView dst;
    View alpha;
    if (!dst.acquire(dst_obj, "dst") || !alpha.acquire(alpha_obj, 2, 4, false, "alpha")) {
        return nullptr;
    }
    if (alpha.rows() != dst.rows() || alpha.cols() != dst.cols()) {
        PyErr_SetString(PyExc_ValueError, "alpha must match dst");
        return nullptr;
    }
    float fg[3];
    for (int c = 0; c < 3; ++c) {
        fg[c] = static_cast<float>(colour[c]) / kMaxByte;
    }
    const Py_ssize_t w = dst.cols();
    const auto* a = alpha.data<const float>();
    Py_BEGIN_ALLOW_THREADS
    parallel_rows(dst.rows(), [&](Py_ssize_t first, Py_ssize_t last) {
        for (Py_ssize_t y = first; y < last; ++y) {
            std::uint8_t* row = dst.row(y);
            for (Py_ssize_t x = 0; x < w; ++x) {
                std::uint8_t* px = row + 4 * x;
                const float weight = a[y * w + x];
                const float keep = 1.0f - weight;
                // Only a pixel the dab reaches takes the colour in place of its old RGB.
                const bool transparent = px[3] == 0 && weight > 0.0f;
                for (int c = 0; c < 3; ++c) {
                    const float bg = transparent ? fg[c] : static_cast<float>(px[c]) / kMaxByte;
                    const float mixed = bg * keep + blend_channel(bg, fg[c], mode) * weight;
                    px[c] = unit_to_byte(mixed);
                }
                const float under = static_cast<float>(px[3]) / kMaxByte;
                px[3] = unit_to_byte(under + (1.0f - under) * weight);
            }
        }
    });
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

// layers._apply_blend_formula: only these three differ from "normal" there.
enum LayerMode { kLayerNormal = 0, kLayerMultiply = 1, kLayerScreen = 2, kLayerOverlay = 3 };

inline float layer_formula(float base, float over, int mode) {
    switch (mode) {
        case kLayerMultiply:
            return base * over;
        case kLayerScreen:
            return 1.0f - (1.0f - base) * (1.0f - over);
        case kLayerOverlay:
            // The layer stack splits at base < 0.5 (the brush at bg <= 0.5).
            return base < 0.5f ? (2.0f * base) * over
                               : 1.0f - (2.0f * (1.0f - base)) * (1.0f - over);
        default:
            return over;
    }
}

// layer_blend(base, dst, overlay: uint8[h, w, 4], mode, opacity): overlay on base by its
// alpha times opacity; base alpha kept.
PyObject* layer_blend(PyObject*, PyObject* args) {
    PyObject* base_obj = nullptr;
    PyObject* dst_obj = nullptr;
    PyObject* over_obj = nullptr;
    int mode = kLayerNormal;
    double opacity = 1.0;
    if (!PyArg_ParseTuple(args, "OOOid", &base_obj, &dst_obj, &over_obj, &mode, &opacity)) {
        return nullptr;
    }
    View base;
    View dst;
    View over;
    if (!rgba_pair(base_obj, dst_obj, base, dst) || !over.acquire(over_obj, 3, 1, false, "overlay")) {
        return nullptr;
    }
    if (over.rows() != base.rows() || over.cols() != base.cols() || over.dim(2) != 4) {
        PyErr_SetString(PyExc_ValueError, "overlay must match base");
        return nullptr;
    }
    const auto* b = base.data<const std::uint8_t>();
    const auto* o = over.data<const std::uint8_t>();
    const float strength = static_cast<float>(std::max(0.0, std::min(1.0, opacity)));
    Py_BEGIN_ALLOW_THREADS
    for_each_pixel(base, dst, [&](const std::uint8_t* p, std::uint8_t* q) {
        const std::uint8_t* v = o + (p - b);
        const float weight = (static_cast<float>(v[3]) / kMaxByte) * strength;
        const float keep = 1.0f - weight;
        for (int c = 0; c < 3; ++c) {
            const float under = static_cast<float>(p[c]) / kMaxByte;
            const float top = static_cast<float>(v[c]) / kMaxByte;
            q[c] = unit_to_byte(under * keep + layer_formula(under, top, mode) * weight);
        }
    });
    Py_END_ALLOW_THREADS
    Py_RETURN_NONE;
}

PyMethodDef kBlendMethods[] = {
    {"brush_blend", brush_blend, METH_VARARGS,
     "brush_blend(dst, alpha, colour, mode): brush dab in a non-normal blend mode."},
    {"layer_blend", layer_blend, METH_VARARGS,
     "layer_blend(base, dst, overlay, mode, opacity): develop layer-stack blend."},
    {nullptr, nullptr, 0, nullptr},
};

}  // namespace

PyMethodDef* imervue_native::blend_methods() {
    return kBlendMethods;
}
