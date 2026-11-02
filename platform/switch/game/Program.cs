using System;
using System.IO;
using Microsoft.Xna.Framework.GamerServices;

namespace Terraria.SwitchPort
{
    internal static class Program
    {
        private static void VerifyGuideAsyncContract()
        {
            object state = new object();
            var pending = new System.Threading.Tasks.TaskCompletionSource<int?>();
            bool callbackRan = false;
            var result = GuideDialogs.Begin(() => pending.Task, value =>
            {
                if (!ReferenceEquals(value.AsyncState, state))
                    throw new InvalidOperationException("Guide callback state was lost");
                callbackRan = true;
            }, state);
            if (!Guide.IsVisible || result.IsCompleted)
                throw new InvalidOperationException("Guide did not retain its pending visibility");
            try
            {
                GuideDialogs.Begin(() => pending.Task, null, null);
                throw new InvalidOperationException("Overlapping Guide operation was accepted");
            }
            catch (GuideAlreadyVisibleException) { }
            pending.SetResult(1);
            if (!System.Threading.SpinWait.SpinUntil(() => result.IsCompleted && callbackRan, 5000))
                throw new InvalidOperationException("Guide completion or callback did not arrive");
            if (!Guide.IsVisible || Guide.EndShowMessageBox(result) != 1 || Guide.IsVisible)
                throw new InvalidOperationException("Guide completion/visibility contract failed");
            try
            {
                GuideDialogs.Begin<int?>(() => throw new IOException("synthetic dialog failure"), null, null);
                throw new InvalidOperationException("Guide discarded an operation failure");
            }
            catch (IOException) { }
            if (Guide.IsVisible)
                throw new InvalidOperationException("Guide remained visible after a failed Begin");
        }

        // Delegate BeginInvoke throws PlatformNotSupportedException on .NET Core;
        // the Switch build replaces it with Tasks (also used by NetworkSession.BeginCreate).
        private static void VerifyAsyncDelegateReplacement()
        {
            var gamer = new SignedInGamer("Verify");
            using var completed = new System.Threading.ManualResetEventSlim();
            IAsyncResult result = gamer.BeginGetAchievements(_ => completed.Set(), null);
            if (!completed.Wait(5000))
                throw new InvalidOperationException("Async achievements callback did not arrive");
            gamer.EndGetAchievements(result);
        }

        public static int Main(string[] args)
        {
            if (args.Length == 1 && args[0] == "--verify-managed")
            {
                if (Terraria.Main.VersionNumber != "Xbox360 v0.7.8" || !Guide.IsTrialMode)
                    throw new InvalidOperationException("Console version or trial default mismatch");
                VerifyGuideAsyncContract();
                VerifyAsyncDelegateReplacement();
                Console.WriteLine("Console 1.00 (patched) game assembly loads; trial defaults to enabled. No game/content execution.");
                return 0;
            }
            try
            {
                const string root = "sdmc:/switch/terraria-port/game";
                // The native host establishes this writable SD working directory
                // before Mono starts. Never resolve sdmc: as a Unix relative path.
                Console.WriteLine("Game working directory: " + Directory.GetCurrentDirectory());
                AppDomain.CurrentDomain.UnhandledException += (_, failure) =>
                    Console.Error.WriteLine("Unhandled game failure: " + failure.ExceptionObject);
                Environment.SetEnvironmentVariable("FNA_PLATFORM_BACKEND", "SDL2");
                Environment.SetEnvironmentVariable("FNA3D_FORCE_DRIVER", "opengl");
                Environment.SetEnvironmentVariable("FNA3D_BACKBUFFER_SCALE_NEAREST", "1");
                if (!Directory.Exists("Content"))
                    throw new DirectoryNotFoundException("Prepared console-1.00 assets are required in " + root + "/Content");
                // The pinned ContentManager supports raw DDS/TGA textures as
                // well as XNB. The official prerequisites use those formats.
                string[] requiredTextures = { "UI/XBController", "UI/XBDPad", "Achievements/Achievement00",
                                              "Fonts/big", "Fonts/stack", "Fonts/combat", "Fonts/combat2",
                                              "Fonts/small", "Fonts/small2" };
                foreach (string asset in requiredTextures)
                {
                    string path = "Content/" + asset;
                    if (!File.Exists(path + ".dds") && !File.Exists(path + ".tga") && !File.Exists(path + ".xnb"))
                        throw new FileNotFoundException("Prepared console texture missing: " + path);
                    if (asset.StartsWith("Fonts/", StringComparison.Ordinal) && File.Exists(path + ".xnb"))
                        throw new InvalidDataException("Raw console SpriteFont shadows the replacement texture: " + path);
                }
                if (!File.Exists("Content/ExtMusic/Music_1.wav"))
                    throw new FileNotFoundException("Prepared music is missing: Content/ExtMusic/Music_1.wav");
                using var game = new Terraria.Main();
                game.Run();
                return 0;
            }
            catch (Exception error)
            {
                Console.Error.WriteLine(error);
                return 1;
            }
        }
    }
}
