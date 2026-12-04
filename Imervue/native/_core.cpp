// Imervue native kernels: the pixel loops that are slow as Python code.
//
// Built as the optional extension ``Imervue.native._core`` (see setup.py).
// Every kernel works on caller-allocated NumPy arrays passed through the
// buffer protocol, so the build needs only a C++17 compiler and the Python
// headers: no NumPy headers, no binding library. Inputs are checked
// (2-D, C-contiguous, item size, matching shapes) before the GIL is released
// for the computation. ``Imervue/native/__init__.py`` wraps these functions
// and falls back to the pure NumPy code when the extension is missing.

#define PY_SSIZE_T_CLEAN
#include <Python.h>

#include <cstdint>
#include <utility>
#include <vector>

namespace {

// A held buffer view, released on scope exit.
class View {
public:
    View() = default;
    View(const View&) = delete;
    View& operator=(const View&) = delete;
    ~View() {
        if (held_) {
            PyBuffer_Release(&buf_);
        }
    }

    // Acquire a C-contiguous 2-D view with the given item size.
    bool acquire(PyObject* obj, Py_ssize_t itemsize, bool writable, const char* name) {
        int flags = PyBUF_C_CONTIGUOUS | PyBUF_FORMAT;
        if (writable) {
            flags |= PyBUF_WRITABLE;
        }
        if (PyObject_GetBuffer(obj, &buf_, flags) != 0) {
            return false;
        }
        held_ = true;
        if (buf_.ndim != 2) {
            PyErr_Format(PyExc_ValueError, "%s must be 2-D", name);
            return false;
        }
        if (buf_.itemsize != itemsize) {
            PyErr_Format(PyExc_TypeError, "%s must have %zd-byte items", name, itemsize);
            return false;
        }
        return true;
    }

    Py_ssize_t rows() const { return buf_.shape[0]; }
    Py_ssize_t cols() const { return buf_.shape[1]; }
    template <typename T>
    T* data() const { return static_cast<T*>(buf_.buf); }

private:
    Py_buffer buf_{};
    bool held_ = false;
};

bool same_shape(const View& a, const View& b) {
    if (a.rows() != b.rows() || a.cols() != b.cols()) {
        PyErr_SetString(PyExc_ValueError, "arrays must have the same shape");
        return false;
    }
    return true;
}

// Scanline 4-connected flood. ``open(i)`` says whether pixel ``i`` may be
// entered, ``visited(i)`` whether it was already stamped, ``stamp(l, r, y)``
// marks the inclusive run [l, r] on row y. Returns the pixels stamped.
template <typename Open, typename Visited, typename Stamp>
Py_ssize_t scanline_flood(Py_ssize_t h, Py_ssize_t w, Py_ssize_t sx, Py_ssize_t sy,
                          Open open, Visited visited, Stamp stamp) {
    Py_ssize_t count = 0;
    std::vector<std::pair<Py_ssize_t, Py_ssize_t>> stack;
    stack.emplace_back(sx, sy);
    while (!stack.empty()) {
        auto [x, y] = stack.back();
        stack.pop_back();
        const Py_ssize_t row = y * w;
        if (visited(row + x) || !open(row + x)) {
            continue;
        }
        Py_ssize_t left = x;
        while (left > 0 && open(row + left - 1) && !visited(row + left - 1)) {
            --left;
        }
        Py_ssize_t right = x;
        while (right < w - 1 && open(row + right + 1) && !visited(row + right + 1)) {
            ++right;
        }
        stamp(left, right, y);
        count += right - left + 1;
        for (Py_ssize_t ny : {y - 1, y + 1}) {
            if (ny < 0 || ny >= h) {
                continue;
            }
            const Py_ssize_t nrow = ny * w;
            bool in_run = false;
            for (Py_ssize_t nx = left; nx <= right; ++nx) {
                const bool fresh = open(nrow + nx) && !visited(nrow + nx);
                if (fresh && !in_run) {
                    stack.emplace_back(nx, ny);
                }
                in_run = fresh;
            }
        }
    }
    return count;
}

// flood_fill4(candidates: uint8/bool[h, w], out: uint8/bool[h, w], sx, sy) -> int
PyObject* flood_fill4(PyObject*, PyObject* args) {
    PyObject* src_obj = nullptr;
    PyObject* dst_obj = nullptr;
    Py_ssize_t sx = 0;
    Py_ssize_t sy = 0;
    if (!PyArg_ParseTuple(args, "OOnn", &src_obj, &dst_obj, &sx, &sy)) {
        return nullptr;
    }
    View src;
    View dst;
    if (!src.acquire(src_obj, 1, false, "candidates") || !dst.acquire(dst_obj, 1, true, "out")
        || !same_shape(src, dst)) {
        return nullptr;
    }
    const Py_ssize_t h = src.rows();
    const Py_ssize_t w = src.cols();
    if (sx < 0 || sy < 0 || sx >= w || sy >= h) {
        PyErr_SetString(PyExc_IndexError, "seed outside the array");
        return nullptr;
    }
    const auto* in = src.data<const std::uint8_t>();
    auto* out = dst.data<std::uint8_t>();
    Py_ssize_t count = 0;
    Py_BEGIN_ALLOW_THREADS
    count = scanline_flood(
        h, w, sx, sy,
        [in](Py_ssize_t i) { return in[i] != 0; },
        [out](Py_ssize_t i) { return out[i] != 0; },
        [out, w](Py_ssize_t l, Py_ssize_t r, Py_ssize_t y) {
            for (Py_ssize_t x = l; x <= r; ++x) {
                out[y * w + x] = 1;
            }
        });
    Py_END_ALLOW_THREADS
    return PyLong_FromSsize_t(count);
}

// label4(mask: uint8/bool[h, w], labels: int32[h, w] (zeroed)) -> int
// Labels are numbered 1..N in raster order of each component's first pixel.
PyObject* label4(PyObject*, PyObject* args) {
    PyObject* src_obj = nullptr;
    PyObject* dst_obj = nullptr;
    if (!PyArg_ParseTuple(args, "OO", &src_obj, &dst_obj)) {
        return nullptr;
    }
    View src;
    View dst;
    if (!src.acquire(src_obj, 1, false, "mask") || !dst.acquire(dst_obj, 4, true, "labels")
        || !same_shape(src, dst)) {
        return nullptr;
    }
    const Py_ssize_t h = src.rows();
    const Py_ssize_t w = src.cols();
    const auto* in = src.data<const std::uint8_t>();
    auto* labels = dst.data<std::int32_t>();
    std::int32_t next = 0;
    Py_BEGIN_ALLOW_THREADS
    for (Py_ssize_t i = 0; i < h * w; ++i) {
        if (in[i] == 0 || labels[i] != 0) {
            continue;
        }
        ++next;
        const std::int32_t label = next;
        scanline_flood(
            h, w, i % w, i / w,
            [in](Py_ssize_t j) { return in[j] != 0; },
            [labels](Py_ssize_t j) { return labels[j] != 0; },
            [labels, w, label](Py_ssize_t l, Py_ssize_t r, Py_ssize_t y) {
                for (Py_ssize_t x = l; x <= r; ++x) {
                    labels[y * w + x] = label;
                }
            });
    }
    Py_END_ALLOW_THREADS
    return PyLong_FromLong(next);
}

PyMethodDef kMethods[] = {
    {"flood_fill4", flood_fill4, METH_VARARGS,
     "flood_fill4(candidates, out, sx, sy) -> int: 4-connected scanline flood from the seed."},
    {"label4", label4, METH_VARARGS,
     "label4(mask, labels) -> int: number 4-connected components 1..N in raster order."},
    {nullptr, nullptr, 0, nullptr},
};

PyModuleDef kModule = {
    PyModuleDef_HEAD_INIT, "_core", "Imervue native pixel kernels.", -1, kMethods,
    nullptr, nullptr, nullptr, nullptr,
};

}  // namespace

PyMODINIT_FUNC PyInit__core() {
    return PyModule_Create(&kModule);
}
