/* Extend mono-nx's supported static-library resolver without altering its source. */
#include "core.h"
#include <stdint.h>

#ifdef TERRARIA_GAME
#define TERRARIA_HANDLE ((void *)(uintptr_t)0xABC00202)
extern void *getsym_TerrariaSwitch(const char *name);
#endif

#define FNA3D_HANDLE ((void *)(uintptr_t)0xABC00200)
#define FAUDIO_HANDLE ((void *)(uintptr_t)0xABC00201)

extern void *getsym_FNA3D(const char *name);
extern void *getsym_FAudio(const char *name);
extern void *__real_dlshim_loadLibrary(const char *name, int flags, char **err, void *user_data);
extern void *__real_dlshim_getSymbol(void *handle, const char *name, char **err, void *user_data);

void *__wrap_dlshim_loadLibrary(const char *name, int flags, char **err, void *user_data)
{
#ifdef TERRARIA_GAME
    if (name && strcmp(name, "TerrariaSwitch") == 0)
        return TERRARIA_HANDLE;
#endif
    if (name && strcmp(name, "FNA3D") == 0)
        return FNA3D_HANDLE;
    if (name && strcmp(name, "FAudio") == 0)
        return FAUDIO_HANDLE;
    return __real_dlshim_loadLibrary(name, flags, err, user_data);
}

void *__wrap_dlshim_getSymbol(void *handle, const char *name, char **err, void *user_data)
{
#ifdef TERRARIA_GAME
    if (handle == TERRARIA_HANDLE)
        return getsym_TerrariaSwitch(name);
#endif
    void *symbol;
    if (handle == FNA3D_HANDLE)
        symbol = getsym_FNA3D(name);
    else if (handle == FAUDIO_HANDLE)
        symbol = getsym_FAudio(name);
    else
        return __real_dlshim_getSymbol(handle, name, err, user_data);
    if (!symbol)
        io_debugf("Missing native FNA import: library=%s symbol=%s",
                  handle == FNA3D_HANDLE ? "FNA3D" : "FAudio", name ? name : "(null)");
    return symbol;
}
