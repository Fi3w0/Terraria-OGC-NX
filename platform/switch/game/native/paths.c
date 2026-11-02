/* SDL2 returns allocated strings: match its ownership/ABI, without changing FNA. */
#include <SDL2/SDL.h>
#include <errno.h>
#include <string.h>
#include <stdint.h>
#include <sys/stat.h>
#include <sys/statvfs.h>

extern int terraria_show_keyboard(const char *, const char *, const char *, int,
                                  char *, unsigned int, unsigned int *);
int32_t terraria_get_sd_free_space(int64_t *available);

void *getsym_TerrariaSwitch(const char *name)
{
    if (name && strcmp(name, "terraria_show_keyboard") == 0)
        return (void *)terraria_show_keyboard;
    if (name && strcmp(name, "terraria_get_sd_free_space") == 0)
        return (void *)terraria_get_sd_free_space;
    SDL_LogError(SDL_LOG_CATEGORY_APPLICATION, "Unresolved TerrariaSwitch import: %s", name ? name : "(null)");
    return NULL;
}

char *__wrap_SDL_GetBasePath(void)
{
    /* The native host sets the game SD directory before initializing Mono. */
    return SDL_strdup("./");
}

char *__wrap_SDL_GetPrefPath(const char *org, const char *app)
{
    (void)org;
    (void)app;
    if ((mkdir("saves", 0777) != 0 && errno != EEXIST) ||
        (mkdir("saves/console-1.00-patched", 0777) != 0 && errno != EEXIST)) {
        SDL_SetError("Could not create the console-1.00-patched save directory: %s", strerror(errno));
        return NULL;
    }
    /* .NET's Unix file APIs treat only '/'-prefixed paths as rooted; a relative
     * root becomes "sdmc:/..." and fails Directory.CreateDirectory. libnx's
     * fsdev resolves a prefix-less '/' path on the cwd device (sdmc, set by the
     * host's chdir), so this names the same directory as the mkdir calls above. */
    return SDL_strdup("/switch/terraria-port/game/saves/console-1.00-patched/");
}

/* The pinned managed DriveInfo getter returns a literal zero; it never calls
 * System.Native. Query the writable SD device explicitly through libnx. */
int32_t terraria_get_sd_free_space(int64_t *available)
{
    struct statvfs stats;
    if (!available)
        return EINVAL;
    if (statvfs("sdmc:/", &stats) != 0)
        return errno ? errno : EIO;
    if (stats.f_frsize == 0 || stats.f_bavail > INT64_MAX / stats.f_frsize)
        return EOVERFLOW;
    *available = (int64_t)((uint64_t)stats.f_bavail * stats.f_frsize);
    return 0;
}
