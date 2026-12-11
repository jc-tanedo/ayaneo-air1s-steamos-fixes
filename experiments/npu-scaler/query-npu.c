#include <drm/amdxdna_accel.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/ioctl.h>
#include <unistd.h>

int main(int argc, char **argv)
{
    if (argc != 2) {
        fprintf(stderr, "Usage: %s /dev/accel/accelN\n", argv[0]);
        return 2;
    }
    int fd = open(argv[1], O_RDWR | O_CLOEXEC);
    if (fd < 0) {
        perror(argv[1]);
        return 1;
    }
    struct amdxdna_drm_query_aie_version version = {0};
    struct amdxdna_drm_get_info query = {
        .param = DRM_AMDXDNA_QUERY_AIE_VERSION,
        .buffer_size = sizeof(version),
        .buffer = (uintptr_t)&version,
    };
    int result = ioctl(fd, DRM_IOCTL_AMDXDNA_GET_INFO, &query);
    if (result < 0)
        perror("AMD XDNA hardware version query");
    else
        printf("AMD XDNA hardware query passed as uid %u (AIE %u.%u).\n",
               (unsigned)geteuid(), version.major, version.minor);
    close(fd);
    return result < 0;
}
