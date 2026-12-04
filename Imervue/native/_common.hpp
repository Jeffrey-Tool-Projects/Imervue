// Shared helpers of the Imervue native kernels (_core.cpp, _develop.cpp).
#ifndef IMERVUE_NATIVE_COMMON_HPP
#define IMERVUE_NATIVE_COMMON_HPP

#define PY_SSIZE_T_CLEAN
#include <Python.h>

#include <algorithm>
#include <cstdint>
#include <thread>
#include <vector>

namespace imervue_native {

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

    // Acquire a C-contiguous view of ``ndim`` dimensions with the given item size.
    bool acquire(PyObject* obj, int ndim, Py_ssize_t itemsize, bool writable, const char* name) {
        int flags = PyBUF_C_CONTIGUOUS | PyBUF_FORMAT;
        if (writable) {
            flags |= PyBUF_WRITABLE;
        }
        if (PyObject_GetBuffer(obj, &buf_, flags) != 0) {
            return false;
        }
        held_ = true;
        if (buf_.ndim != ndim) {
            PyErr_Format(PyExc_ValueError, "%s must be %d-D", name, ndim);
            return false;
        }
        if (buf_.itemsize != itemsize) {
            PyErr_Format(PyExc_TypeError, "%s must have %zd-byte items", name, itemsize);
            return false;
        }
        return true;
    }

    Py_ssize_t dim(int i) const { return buf_.shape[i]; }
    Py_ssize_t rows() const { return buf_.shape[0]; }
    Py_ssize_t cols() const { return buf_.shape[1]; }
    template <typename T>
    T* data() const { return static_cast<T*>(buf_.buf); }

private:
    Py_buffer buf_{};
    bool held_ = false;
};

inline bool same_shape(const View& a, const View& b) {
    if (a.rows() != b.rows() || a.cols() != b.cols()) {
        PyErr_SetString(PyExc_ValueError, "arrays must have the same shape");
        return false;
    }
    return true;
}

inline bool require_columns(const View& v, Py_ssize_t cols, const char* name) {
    if (v.cols() != cols) {
        PyErr_Format(PyExc_ValueError, "%s must have %zd columns", name, cols);
        return false;
    }
    return true;
}

// How many row bands parallel_bands splits ``rows`` into.
inline Py_ssize_t band_count(Py_ssize_t rows) {
    constexpr Py_ssize_t kMinRowsPerBand = 32;
    const Py_ssize_t hardware = std::max<Py_ssize_t>(1, std::thread::hardware_concurrency());
    return std::max<Py_ssize_t>(1, std::min(hardware, rows / kMinRowsPerBand));
}

// Run ``work(band, first_row, end_row)`` for each of band_count(rows) bands
// of [0, rows), one thread per band. Called with the GIL released; ``work``
// must not touch Python objects.
template <typename Work>
void parallel_bands(Py_ssize_t rows, Work work) {
    const Py_ssize_t bands = band_count(rows);
    const Py_ssize_t step = (rows + bands - 1) / std::max<Py_ssize_t>(bands, 1);
    std::vector<std::thread> threads;
    threads.reserve(static_cast<std::size_t>(bands));
    for (Py_ssize_t b = 1; b < bands; ++b) {
        const Py_ssize_t first = std::min(rows, b * step);
        const Py_ssize_t last = std::min(rows, first + step);
        threads.emplace_back([&work, b, first, last] { work(b, first, last); });
    }
    work(Py_ssize_t{0}, Py_ssize_t{0}, std::min(rows, step));
    for (std::thread& t : threads) {
        t.join();
    }
}

// Run ``work(first_row, end_row)`` over [0, rows) split into bands across threads.
template <typename Work>
void parallel_rows(Py_ssize_t rows, Work work) {
    parallel_bands(rows, [&work](Py_ssize_t, Py_ssize_t first, Py_ssize_t last) {
        if (first < last) {
            work(first, last);
        }
    });
}

// Acquire src (read) and dst (write) as matching HxWx4 uint8 arrays.
inline bool rgba_pair(PyObject* src_obj, PyObject* dst_obj, View& src, View& dst) {
    if (!src.acquire(src_obj, 3, 1, false, "src") || !dst.acquire(dst_obj, 3, 1, true, "dst")) {
        return false;
    }
    if (src.dim(2) != 4 || dst.dim(2) != 4 || src.rows() != dst.rows() || src.cols() != dst.cols()) {
        PyErr_SetString(PyExc_ValueError, "src and dst must be matching HxWx4 arrays");
        return false;
    }
    return true;
}

// Run ``pixel(in, out)`` over every RGBA pixel, alpha copied first.
template <typename Pixel>
void for_each_pixel(const View& src, const View& dst, Pixel pixel) {
    const Py_ssize_t w = src.cols();
    const auto* in = src.data<const std::uint8_t>();
    auto* out = dst.data<std::uint8_t>();
    parallel_rows(src.rows(), [&](Py_ssize_t first, Py_ssize_t last) {
        for (Py_ssize_t i = first * w; i < last * w; ++i) {
            const std::uint8_t* p = in + 4 * i;
            std::uint8_t* q = out + 4 * i;
            q[3] = p[3];
            pixel(p, q);
        }
    });
}

// A writable HxWx4 uint8 view whose rows may be apart (a slice of a bigger
// canvas): pixels and channels contiguous, any row stride.
class RowView {
public:
    RowView() = default;
    RowView(const RowView&) = delete;
    RowView& operator=(const RowView&) = delete;
    ~RowView() {
        if (held_) {
            PyBuffer_Release(&buf_);
        }
    }

    bool acquire(PyObject* obj, const char* name) {
        if (PyObject_GetBuffer(obj, &buf_, PyBUF_STRIDES | PyBUF_FORMAT | PyBUF_WRITABLE) != 0) {
            return false;
        }
        held_ = true;
        if (buf_.ndim != 3 || buf_.itemsize != 1 || buf_.shape[2] != 4 || buf_.strides[2] != 1
            || buf_.strides[1] != 4) {
            PyErr_Format(PyExc_ValueError, "%s must be HxWx4 uint8 with contiguous rows", name);
            return false;
        }
        return true;
    }

    Py_ssize_t rows() const { return buf_.shape[0]; }
    Py_ssize_t cols() const { return buf_.shape[1]; }
    std::uint8_t* row(Py_ssize_t y) const {
        return static_cast<std::uint8_t*>(buf_.buf) + y * buf_.strides[0];
    }

private:
    Py_buffer buf_{};
    bool held_ = false;
};

// The develop-pipeline functions of _develop.cpp, the effects of _effects.cpp
// and the blend modes of _blend.cpp, added to the module at import.
PyMethodDef* develop_methods();
PyMethodDef* effects_methods();
PyMethodDef* blend_methods();

}  // namespace imervue_native

#endif  // IMERVUE_NATIVE_COMMON_HPP
