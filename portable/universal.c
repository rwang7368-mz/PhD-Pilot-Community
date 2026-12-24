// Universal 2 front end. PyInstaller archives must remain separate per CPU.
#include <mach-o/dyld.h>
#include <limits.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#if defined(__arm64__)
#define CPU "arm64"
#elif defined(__x86_64__)
#define CPU "x86_64"
#else
#error Unsupported architecture
#endif

int main(int argc, char **argv) {
    char file[PATH_MAX], path[PATH_MAX];
    uint32_t len = sizeof(file);
    if (_NSGetExecutablePath(file, &len) || !realpath(file, path)) return 1;
    char *name = strrchr(path, '/');
    if (!name) return 1;
    *name = 0;
    int n = snprintf(file, sizeof(file), "%s/PhDPilot-" CPU, path);
    if (n < 0 || n >= (int)sizeof(file)) return 1;
    if (argc > 1 && !strcmp(argv[1], "--check"))
        fprintf(stderr, "Universal 2 selected " CPU "\n");
    argv[0] = file;
    execv(file, argv);
    perror("PhD Pilot launch");
    return 1;
}
