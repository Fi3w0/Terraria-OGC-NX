/* Native host for the generated-texture FNA sample; no Terraria assets. */
#include "core.h"
#include <errno.h>
#include <fcntl.h>
#include <sys/iosupport.h>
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

#ifdef TERRARIA_GAME
#define GAME_LOG_PATH "sdmc:/switch/terraria-port/game.log"
static int game_log_fd = -1;

static ssize_t game_log_write(struct _reent *r, void *fd, const char *ptr, size_t len)
{
    (void)r;
    (void)fd;
    return write(game_log_fd, ptr, len);
}

/* mono-nx's file_io_redirect logs through a fully buffered FILE that is only
 * flushed on a clean exit, so a hang or HOME close loses the final lines.
 * Write each stdout/stderr line straight to the log instead. */
static bool redirect_game_log(void)
{
    static devoptab_t game_log_device = {.name = "gamelog", .write_r = game_log_write};
    game_log_fd = open(GAME_LOG_PATH, O_WRONLY | O_CREAT | O_APPEND, 0666);
    if (game_log_fd < 0)
        return false;
    devoptab_list[STD_OUT] = &game_log_device;
    devoptab_list[STD_ERR] = &game_log_device;
    setvbuf(stdout, NULL, _IOLBF, 0);
    setvbuf(stderr, NULL, _IOLBF, 0);
    printf("--- starting log ---\n");
    return true;
}
#endif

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
#ifdef TERRARIA_GAME
    if (!redirect_game_log()) {
        unsigned int error = errno;
        romfsExit();
        return startup_failure("Cannot open " GAME_LOG_PATH, error);
    }
#endif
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
