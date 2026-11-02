/* SDL2 returns allocated strings: match its ownership/ABI, without changing FNA. */
#include <SDL2/SDL.h>
#include <errno.h>
#include <string.h>
#include <stdint.h>
#include <sys/stat.h>
#include <sys/statvfs.h>

extern int terraria_show_keyboard(const char *, const char *, const char *, int,
                                  char *, unsigned int, unsigned int *);

void *getsym_TerrariaSwitch(const char *name)
{
    if (name && strcmp(name, "terraria_show_keyboard") == 0)
        return (void *)terraria_show_keyboard;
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

/* Layout of .NET's Interop.Sys.MountPointInformation (pal_mount.h). */
typedef struct {
    uint64_t AvailableFreeSpace;
    uint64_t TotalFreeSpace;
    uint64_t TotalSize;
} MountPointInformation;

/* mono-nx links the WASI pal_mount, whose GetSpaceInfoForMountPoint always
 * fails, so DriveInfo cannot report free space and the game refuses to save.
 * libnx implements statvfs for fsdev devices (sdmc via the cwd device). */
int32_t __wrap_SystemNative_GetSpaceInfoForMountPoint(const char *name, MountPointInformation *mpi)
{
    struct statvfs stats;
    if (!name || !mpi) {
        errno = EINVAL;
        return -1;
    }
    if (statvfs(name, &stats) != 0)
        return -1;
    mpi->AvailableFreeSpace = (uint64_t)stats.f_bavail * stats.f_frsize;
    mpi->TotalFreeSpace = (uint64_t)stats.f_bfree * stats.f_frsize;
    mpi->TotalSize = (uint64_t)stats.f_blocks * stats.f_frsize;
    return 0;
}
