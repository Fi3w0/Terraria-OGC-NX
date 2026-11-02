/* Native host for the generated-texture FNA sample; no Terraria assets. */
#include "core.h"
#include <errno.h>
#include <sys/stat.h>
#include <unistd.h>

static int startup_failure(const char *message, unsigned int code)
{
    if (!consoleInit(NULL))
        return 1;
    printf("FNA probe startup failed: %s\nCode: 0x%08x\nPress PLUS to exit.\n", message, code);
    padConfigureInput(1, HidNpadStyleSet_NpadStandard);
    PadState pad;
    padInitializeDefault(&pad);
    while (appletMainLoop()) {
        padUpdate(&pad);
        if (padGetButtonsDown(&pad) & HidNpadButton_Plus)
            break;
        consoleUpdate(NULL);
    }
    consoleExit(NULL);
    return 1;
}

int main(int argc, char **argv)
{
    (void)argc;
    (void)argv;
    Result rc = romfsInit();
    if (R_FAILED(rc))
        return startup_failure("RomFS could not be mounted", rc);
    if ((mkdir("sdmc:/switch", 0777) != 0 && errno != EEXIST) ||
        (mkdir("sdmc:/switch/terraria-port", 0777) != 0 && errno != EEXIST) ||
        chdir("romfs:/") != 0) {
        unsigned int error = errno;
        romfsExit();
        return startup_failure("SD directory or RomFS working directory unavailable", error);
    }
    if (!application_initialize("romfs:/probe.ini")) {
        romfsExit();
        return startup_failure("Mono runtime configuration failed", 0);
    }
    /* Same static module-registration ABI as the pinned mono-nx AOT example. */
#define REGISTER_MODULE(name) do { extern void *name; mono_aot_register_module(name); } while (0)
#include "modules.h"
#undef REGISTER_MODULE
    mono_jit_set_aot_mode(MONO_AOT_MODE_FULL);
    application_configure_mono();
    MonoDomain *domain = mono_jit_init("terraria_fna_probe");
    if (!domain) {
        fatal_error("Mono domain initialization failed");
        return 1;
    }
    MonoAssembly *assembly = mono_domain_assembly_open(domain, "TerrariaFnaProbe.dll");
    if (!assembly) {
        fatal_error("FNA probe assembly loading failed");
        return 1;
    }
    char *managed_argv[] = {"TerrariaFnaProbe.dll"};
    int result = mono_jit_exec(domain, assembly, 1, managed_argv);
    io_debugf("Managed FNA probe returned %d", result);
    mono_jit_cleanup(domain);
    romfsExit();
    application_terminate();
    return result;
}
