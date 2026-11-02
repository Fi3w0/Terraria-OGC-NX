/* UTF-8 software keyboard bridge, against the pinned libnx swkbd.h API. */
#include <switch.h>
#include <stddef.h>

/* 1: accepted, 0: user cancelled, -1: failed with a libnx Result in error. */
int terraria_show_keyboard(const char *title, const char *description,
                           const char *initial, int password,
                           char *output, unsigned int capacity, unsigned int *error)
{
    if (!output || capacity < 2048 || !error)
        return -1;
    *error = 0;
    output[0] = '\0';
    SwkbdConfig keyboard;
    Result result = swkbdCreate(&keyboard, 0);
    if (R_FAILED(result)) {
        *error = result;
        return -1;
    }
    if (password)
        swkbdConfigMakePresetPassword(&keyboard);
    else
        swkbdConfigMakePresetDefault(&keyboard);
    swkbdConfigSetHeaderText(&keyboard, title ? title : "");
    swkbdConfigSetGuideText(&keyboard, description ? description : "");
    swkbdConfigSetInitialText(&keyboard, initial ? initial : "");
    /* The keyboard limit is in UTF-16 characters; reserve worst-case UTF-8. */
    swkbdConfigSetStringLenMax(&keyboard, 128);
    result = swkbdShow(&keyboard, output, capacity);
    swkbdClose(&keyboard);
    if (result == MAKERESULT(Module_Libnx, LibnxError_LibAppletBadExit))
        return 0;
    if (R_FAILED(result)) {
        *error = result;
        return -1;
    }
    return 1;
}
