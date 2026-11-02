/* Asset-free platform diagnostic. This is not the Terraria game or an FNA test. */
#include <errno.h>
#include <inttypes.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>

#include <SDL.h>
#include <switch.h>

#define DATA_DIR "sdmc:/switch/terraria-port"
#define LOG_PATH DATA_DIR "/probe.log"

static FILE *log_file;
static bool log_failed;

static void record(const char *format, ...) __attribute__((format(printf, 1, 2)));

static void record(const char *format, ...)
{
    if (!log_file || log_failed)
        return;
    va_list args;
    va_start(args, format);
    int written = vfprintf(log_file, format, args);
    va_end(args);
    if (written < 0 || fputc('\n', log_file) == EOF || fflush(log_file) != 0)
        log_failed = true;
}

static void sdl_log(void *userdata, int category, SDL_LogPriority priority,
                    const char *message)
{
    (void)userdata;
    record("SDL category=%d priority=%d: %s", category, (int)priority, message);
}

static int fill(SDL_Renderer *renderer, SDL_Rect rectangle, Uint8 r, Uint8 g, Uint8 b)
{
    if (SDL_SetRenderDrawColor(renderer, r, g, b, 255) != 0)
        return -1;
    return SDL_RenderFillRect(renderer, &rectangle);
}

static int draw(SDL_Renderer *renderer, SDL_GameController *controller, Uint64 frame)
{
    if (SDL_SetRenderDrawColor(renderer, 20, 20, 20, 255) != 0 ||
        SDL_RenderClear(renderer) != 0)
        return -1;
    /* Fixed RGB patches and a moving white marker expose color/presentation faults. */
    if (fill(renderer, (SDL_Rect){0, 0, 426, 80}, 255, 0, 0) != 0 ||
        fill(renderer, (SDL_Rect){426, 0, 427, 80}, 0, 255, 0) != 0 ||
        fill(renderer, (SDL_Rect){853, 0, 427, 80}, 0, 0, 255) != 0 ||
        fill(renderer, (SDL_Rect){(int)(frame % 1248), 680, 32, 20}, 255, 255, 255) != 0)
        return -1;
    if (!controller)
        return fill(renderer, (SDL_Rect){0, 100, 1280, 40}, 255, 0, 0);
    for (int stick = 0; stick < 2; ++stick) {
        int center = stick == 0 ? 340 : 940;
        SDL_GameControllerAxis x_axis = stick == 0 ? SDL_CONTROLLER_AXIS_LEFTX : SDL_CONTROLLER_AXIS_RIGHTX;
        SDL_GameControllerAxis y_axis = stick == 0 ? SDL_CONTROLLER_AXIS_LEFTY : SDL_CONTROLLER_AXIS_RIGHTY;
        int x = SDL_GameControllerGetAxis(controller, x_axis) * 150 / 32768;
        int y = SDL_GameControllerGetAxis(controller, y_axis) * 150 / 32768;
        if (fill(renderer, (SDL_Rect){center - 160, 260, 320, 320}, 65, 65, 65) != 0 ||
            fill(renderer, (SDL_Rect){center + x - 6, 420 + y - 6, 12, 12}, 255, 255, 255) != 0)
            return -1;
    }
    for (int button = 0; button < SDL_CONTROLLER_BUTTON_MAX; ++button) {
        Uint8 held = SDL_GameControllerGetButton(controller, (SDL_GameControllerButton)button);
        if (fill(renderer, (SDL_Rect){24 + button * 56, 170, 42, 42},
                 held ? 255 : 60, held ? 255 : 60, held ? 255 : 60) != 0)
            return -1;
    }
    for (int trigger = 0; trigger < 2; ++trigger) {
        SDL_GameControllerAxis axis = trigger == 0 ? SDL_CONTROLLER_AXIS_TRIGGERLEFT : SDL_CONTROLLER_AXIS_TRIGGERRIGHT;
        int value = SDL_GameControllerGetAxis(controller, axis);
        if (value < 0)
            value = 0;
        if (fill(renderer, (SDL_Rect){180 + trigger * 600, 610, value * 320 / 32767, 24}, 0, 255, 0) != 0)
            return -1;
    }
    return 0;
}

static SDL_GameController *open_controller(void)
{
    for (int i = 0; i < SDL_NumJoysticks(); ++i) {
        if (!SDL_IsGameController(i))
            continue;
        SDL_GameController *controller = SDL_GameControllerOpen(i);
        if (controller) {
            const char *name = SDL_GameControllerName(controller);
            record("controller=%s", name ? name : "(unnamed)");
            return controller;
        }
        record("controller open failed: %s", SDL_GetError());
    }
    return NULL;
}

static int graphics_probe(PadState *pad, char *error, size_t error_size)
{
    SDL_Window *window = NULL;
    SDL_Renderer *renderer = NULL;
    SDL_GameController *controller = NULL;
    const char *stage = "SDL_Init";
    int result = -1;
    SDL_LogSetOutputFunction(sdl_log, NULL);
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_GAMECONTROLLER) != 0)
        goto cleanup;
    stage = "SDL_CreateWindow";
    window = SDL_CreateWindow("Terraria platform probe", 0, 0, 1280, 720, 0);
    if (!window)
        goto cleanup;
    stage = "SDL_CreateRenderer";
    renderer = SDL_CreateRenderer(window, -1, SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC);
    if (!renderer)
        goto cleanup;
    stage = "renderer configuration";
    SDL_RendererInfo info;
    if (SDL_GetRendererInfo(renderer, &info) != 0 || SDL_RenderSetLogicalSize(renderer, 1280, 720) != 0)
        goto cleanup;
    record("renderer=%s flags=0x%08" PRIx32 " (accelerated requested)", info.name, info.flags);
    if (!(info.flags & SDL_RENDERER_ACCELERATED)) {
        SDL_SetError("Renderer is not accelerated");
        goto cleanup;
    }
    controller = open_controller();
    if (!controller)
        record("no mapped SDL controller found; red bar shown until one attaches");
    record("graphics started; physical MINUS returns to console; PLUS exits");
    Uint64 frame = 0;
    Uint64 previous_buttons = 0;
    bool done = false;
    while (!done && appletMainLoop() && !log_failed) {
        SDL_Event event;
        while (SDL_PollEvent(&event)) {
            if (event.type == SDL_QUIT)
                done = true;
            if (event.type == SDL_CONTROLLERDEVICEADDED && !controller)
                controller = open_controller();
            if (event.type == SDL_APP_WILLENTERBACKGROUND || event.type == SDL_APP_DIDENTERFOREGROUND)
                record("SDL lifecycle event=0x%08" PRIx32, event.type);
        }
        if (done)
            break;
        if (controller && !SDL_GameControllerGetAttached(controller)) {
            record("controller detached");
            SDL_GameControllerClose(controller);
            controller = open_controller();
        }
        padUpdate(pad);
        Uint64 buttons = padGetButtons(pad);
        if (buttons != previous_buttons) {
            HidAnalogStickState left = padGetStickPos(pad, 0);
            HidAnalogStickState right = padGetStickPos(pad, 1);
            record("raw held=0x%016" PRIx64 " left=%d,%d right=%d,%d",
                   buttons, left.x, left.y, right.x, right.y);
            previous_buttons = buttons;
        }
        if (controller && (padGetButtonsDown(pad) != 0 || padGetButtonsUp(pad) != 0)) {
            Uint32 logical = 0;
            for (int b = 0; b < SDL_CONTROLLER_BUTTON_MAX; ++b)
                logical |= (Uint32)SDL_GameControllerGetButton(controller, (SDL_GameControllerButton)b) << b;
            record("SDL held=0x%08" PRIx32 " triggers=%d,%d", logical,
                   SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_TRIGGERLEFT),
                   SDL_GameControllerGetAxis(controller, SDL_CONTROLLER_AXIS_TRIGGERRIGHT));
        }
        if (padGetButtonsDown(pad) & (HidNpadButton_Plus | HidNpadButton_Minus))
            break;
        stage = "drawing";
        if (draw(renderer, controller, frame++) != 0)
            goto cleanup;
        SDL_RenderPresent(renderer);
    }
    if (log_failed) {
        stage = "diagnostic log";
        SDL_SetError("SD log write failed");
        goto cleanup;
    }
    record("graphics frames=%" PRIu64 " (not a game FPS benchmark)", frame);
    result = 0;
cleanup:
    if (result != 0) {
        snprintf(error, error_size, "%s: %s", stage, SDL_GetError());
        record("graphics failed: %s", error);
    }
    if (controller)
        SDL_GameControllerClose(controller);
    if (renderer)
        SDL_DestroyRenderer(renderer);
    if (window)
        SDL_DestroyWindow(window);
    SDL_Quit();
    return result;
}

int main(int argc, char **argv)
{
    (void)argc;
    (void)argv;
    consoleInit(NULL);
    padConfigureInput(1, HidNpadStyleSet_NpadStandard);
    PadState pad;
    padInitializeDefault(&pad);
    bool application = appletGetAppletType() == AppletType_Application;
    if ((mkdir("sdmc:/switch", 0777) != 0 && errno != EEXIST) ||
        (mkdir(DATA_DIR, 0777) != 0 && errno != EEXIST)) {
        printf("Cannot create diagnostic directory: %s\n", strerror(errno));
    } else {
        log_file = fopen(LOG_PATH, "a");
        if (!log_file)
            printf("Cannot open diagnostic log: %s\n", strerror(errno));
    }
    record("\nTerraria platform probe 0.1.0; application_mode=%d; HOS=0x%08" PRIx32,
           application, hosversionGet());
    u64 total = 0, used = 0;
    Result total_rc = svcGetInfo(&total, InfoType_TotalMemorySize, CUR_PROCESS_HANDLE, 0);
    Result used_rc = svcGetInfo(&used, InfoType_UsedMemorySize, CUR_PROCESS_HANDLE, 0);
    record("memory total=%" PRIu64 " rc=0x%08" PRIx32 " used=%" PRIu64 " rc=0x%08" PRIx32,
           total, total_rc, used, used_rc);
    printf("Terraria platform probe -- not the game\n");
    printf("Application mode: %s\n", application ? "yes" : "NO: hold R while launching a game");
    printf("Log: %s\n", log_file && !log_failed ? LOG_PATH : "UNAVAILABLE -- graphics test disabled");
    printf("A: SDL2 graphics test (application mode required)\nPLUS: exit\n");
    bool failed = !log_file || log_failed;
    while (appletMainLoop()) {
        padUpdate(&pad);
        if (padGetButtonsDown(&pad) & HidNpadButton_Plus)
            break;
        if (application && log_file && !log_failed && (padGetButtonsDown(&pad) & HidNpadButton_A)) {
            char error[256] = "";
            consoleExit(NULL);
            int result = graphics_probe(&pad, error, sizeof(error));
            consoleInit(NULL);
            printf("SDL2 graphics: %s\n", result == 0 ? "ended normally" : error);
            printf("Hardware observations must still be recorded manually.\nPLUS: exit\n");
            failed |= result != 0 || log_failed;
            if (padGetButtons(&pad) & HidNpadButton_Plus)
                break;
        }
        HidAnalogStickState left = padGetStickPos(&pad, 0);
        HidAnalogStickState right = padGetStickPos(&pad, 1);
        printf("\x1b[10;1HHeld: %016" PRIx64 "  connected: %d\n", padGetButtons(&pad), padIsConnected(&pad));
        printf("Left: %6d %6d  Right: %6d %6d\n", left.x, left.y, right.x, right.y);
        if (log_failed)
            printf("LOG WRITE FAILED: check SD free space/permissions.\n");
        consoleUpdate(NULL);
    }
    record("probe exiting; earlier_failure=%d", failed);
    if (log_file && fclose(log_file) != 0)
        failed = true;
    consoleExit(NULL);
    return failed || log_failed ? 1 : 0;
}
