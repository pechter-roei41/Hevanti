// The shell of the spike app: our own signed binary that runs the Python inside the bundle, in this same process.
// The program itself (content/) is outside the bundle, so it can be replaced without changing the signature.
#include <dlfcn.h>
#include <limits.h>
#include <mach-o/dyld.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifndef BUILD_ID
#define BUILD_ID "1"
#endif
__attribute__((used)) static const char build_id[] = "hevanti-spike-shell-build-" BUILD_ID;

int main(int argc, char **argv) {
    char raw[PATH_MAX], exe[PATH_MAX], home[PATH_MAX], lib[PATH_MAX], script[PATH_MAX];
    uint32_t size = sizeof raw;
    if (_NSGetExecutablePath(raw, &size) || !realpath(raw, exe)) return 70;
    *strrchr(exe, '/') = 0;   // .../Contents/MacOS
    *strrchr(exe, '/') = 0;   // .../Contents
    snprintf(home, sizeof home, "%s/Resources/python", exe);
    snprintf(lib, sizeof lib, "%s/lib/libpython3.12.dylib", home);
    snprintf(script, sizeof script, "%s/Library/Application Support/HevantiSpike/content/main.py", getenv("HOME"));
    setenv("PYTHONHOME", home, 1);
    setenv("PYTHONNOUSERSITE", "1", 1);
    setenv("PYTHONDONTWRITEBYTECODE", "1", 1);   // a .pyc written into the bundle would break its signature
    setenv("PYTHONUTF8", "1", 1);
    setenv("PYTHONUNBUFFERED", "1", 1);

    void *py = dlopen(lib, RTLD_NOW | RTLD_GLOBAL);
    if (!py) { fprintf(stderr, "dlopen: %s\n", dlerror()); return 71; }
    int (*run)(int, char **) = (int (*)(int, char **))dlsym(py, "Py_BytesMain");
    if (!run) { fprintf(stderr, "dlsym: %s\n", dlerror()); return 72; }

    char **args = calloc((size_t)argc + 2, sizeof *args);
    args[0] = argv[0];
    args[1] = script;
    for (int i = 1; i < argc; i++) args[i + 1] = argv[i];
    return run(argc + 1, args);
}
