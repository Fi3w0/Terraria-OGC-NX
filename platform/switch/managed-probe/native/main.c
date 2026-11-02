/* Native host for the generated-texture FNA sample; no Terraria assets. */
#include "core.h"
#include <errno.h>
#include <sys/stat.h>
#include <unistd.h>

#ifdef TERRARIA_GAME
#define MANAGED_ASSEMBLY "TerrariaOGC.Switch.dll"
#define MANAGED_DOMAIN MANAGED_ASSEMBLY
#define MANAGED_PATH "romfs:/" MANAGED_ASSEMBLY
#define CONFIG_PATH "romfs:/game.ini"
#else
#define MANAGED_ASSEMBLY "TerrariaFnaProbe.dll"
#define MANAGED_DOMAIN "terraria_fna_probe"
#define MANAGED_PATH MANAGED_ASSEMBLY
#define CONFIG_PATH "romfs:/probe.ini"
#endif

static int startup_failure(const char *message, unsigned int code)
{
    if (!consoleInit(NULL))
        return 1;
    printf("Managed startup failed: %s\nCode: 0x%08x\nPress PLUS to exit.\n", message, code);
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
    if (!application_initialize(CONFIG_PATH)) {
        romfsExit();
        return startup_failure("Mono runtime configuration failed", 0);
    }
#ifdef TERRARIA_GAME
    mono_set_assemblies_path("romfs:/");
    if ((mkdir("sdmc:/switch/terraria-port/game", 0777) != 0 && errno != EEXIST) ||
        chdir("sdmc:/switch/terraria-port/game") != 0)
        return startup_failure("Game SD working directory unavailable", errno);
#endif
    /* Same static module-registration ABI as the pinned mono-nx AOT example. */
#define REGISTER_MODULE(name) do { extern void *name; mono_aot_register_module(name); } while (0)
#include "modules.h"
#undef REGISTER_MODULE
    mono_jit_set_aot_mode(MONO_AOT_MODE_FULL);
    application_configure_mono();
    MonoDomain *domain = mono_jit_init(MANAGED_DOMAIN);
    if (!domain) {
        fatal_error("Mono domain initialization failed");
        return 1;
    }
    MonoAssembly *assembly = mono_domain_assembly_open(domain, MANAGED_PATH);
    if (!assembly) {
        fatal_error("FNA probe assembly loading failed");
        return 1;
    }
    char *managed_argv[] = {MANAGED_ASSEMBLY};
    int result = mono_jit_exec(domain, assembly, 1, managed_argv);
    io_debugf("Managed assembly returned %d", result);
    mono_jit_cleanup(domain);
#ifdef TERRARIA_GAME
    if (result != 0)
        startup_failure("Game failed. See sdmc:/switch/terraria-port/game.log", result);
#endif
    romfsExit();
    application_terminate();
    return result;
}
