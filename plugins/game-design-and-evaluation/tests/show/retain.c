/* Takes a graphics card away from the process it's loaded into, and from no other, the way a card is lost that other programs fill: CUDA gives it out as many times as GIVEN says and refuses it from then
   on. RETAINED names a file that grows by a byte each time somebody asks for it. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static int (*retain)(void **, int);

static int sometimes(void **context, int device) {
    int count = open(getenv("RETAINED"), O_CREAT | O_APPEND | O_WRONLY, 0600);
    int asked = count < 0 || write(count, ".", 1) != 1 ? 0 : (int)lseek(count, 0, SEEK_CUR);
    close(count);
    return asked > atoi(getenv("GIVEN")) ? 999 : retain(context, device); /* CUDA_ERROR_UNKNOWN */
}

void *dlsym(void *from, const char *name) {
    static void *(*own)(void *, const char *);
    const char *versions[] = {"GLIBC_2.2.5", "GLIBC_2.17", "GLIBC_2.34"};
    for (int i = 0; !own && i < 3; i++) own = (void *(*)(void *, const char *))dlvsym(RTLD_NEXT, "dlsym", versions[i]);
    void *found = own(from, name);
    if (!found || strcmp(name, "cuDevicePrimaryCtxRetain") != 0) return found;
    retain = (int (*)(void **, int))found;
    return (void *)sometimes;
}
