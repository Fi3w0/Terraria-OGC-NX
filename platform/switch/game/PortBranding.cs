using System.IO;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;

namespace Terraria.SwitchPort
{
    internal static class PortBranding
    {
        private static Texture2D splash;
        private static int splashFrame;

        internal static bool SplashPending => splash != null;

        internal static void Load(GraphicsDevice device)
        {
            // Optional local artwork, packaged only when --splash-logo is supplied.
            const string path = "romfs:/port-logo.png";
            if (!File.Exists(path)) return;
            using var stream = File.OpenRead(path);
            splash = Texture2D.FromStream(device, stream);
        }

        internal static void DrawSplash()
        {
            if (splash == null) return;
            // Match the original logos: 16-frame fades and a 120-frame hold.
            if (++splashFrame >= 152)
            {
                splash.Dispose();
                splash = null;
                return;
            }
            float fade = System.Math.Min(1f, System.Math.Min(splashFrame, 152 - splashFrame) / 16f);
            var position = new Vector2((Main.ResolutionWidth - splash.Width) / 2,
                                       (Main.ResolutionHeight - splash.Height) / 2);
            Main.SpriteBatch.Begin(SpriteSortMode.Deferred, BlendState.NonPremultiplied,
                                   SamplerState.PointClamp, null, null);
            // FromStream keeps straight-alpha PNG pixels; fade alpha only.
            Main.SpriteBatch.Draw(splash, position, new Color(255, 255, 255, (int)(255 * fade)));
            Main.SpriteBatch.End();
        }

        internal static void DrawCredit()
        {
            if (UI.MainUI.CurMenuMode == MenuMode.TITLE)
                UI.DrawStringCT(UI.BoldSmallFont, "Switch port - Made by fi3w0",
                                Main.ResolutionWidth / 2, Main.ResolutionHeight - 32, Color.White);
        }
    }
}
