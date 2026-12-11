#include <cstdint>
#include <unistd.h>
#include <pybind11/pybind11.h>
#include <xrt/xrt_bo.h>
#include <xrt/xrt_device.h>

namespace py = pybind11;

PYBIND11_MODULE(air1s_buffers, module) {
    module.def("export_plane", [](xrt::bo &buffer) {
        int fd = dup(buffer.export_buffer());
        if (fd < 0) throw std::runtime_error("Could not duplicate NPU buffer fd");
        return fd;
    });
    module.def("register_buffer", [](const xrt::device &device, py::memoryview frame, int group) {
        const auto *view = PyMemoryView_GET_BUFFER(frame.ptr());
        if (view->readonly || view->len <= 0 || !PyBuffer_IsContiguous(view, 'C'))
            throw py::value_error("Expected a writable contiguous frame");
        void *address = view->buf;
        if (reinterpret_cast<uintptr_t>(address) % sysconf(_SC_PAGESIZE))
            throw py::value_error("Shared frame must be page aligned");
        return xrt::bo(device, address, static_cast<size_t>(view->len), xrt::bo::flags::host_only, group);
    }, py::keep_alive<0, 2>());
}
