/* SDL2 returns allocated strings: match its ownership/ABI, without changing FNA. */
#include <SDL2/SDL.h>
#include <errno.h>
#include <string.h>
#include <sys/stat.h>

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
    return SDL_strdup("saves/console-1.00-patched/");
}
