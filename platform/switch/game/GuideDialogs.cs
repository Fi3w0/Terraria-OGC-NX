using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading.Tasks;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using Microsoft.Xna.Framework.Input;

namespace Terraria.SwitchPort
{
    // Replaces desktop Forms only in the Switch build. Uses the game's own font
    // and panel drawing; the Horizon software keyboard is provided by libnx.
    internal static class GuideDialogs
    {
        private static TaskCompletionSource<int?> message;
        private static string title, text;
        private static List<string> buttons;
        private static int selected;
        private static PlayerIndex player;
        private static GamePadState previous;

        [DllImport("TerrariaSwitch", CallingConvention = CallingConvention.Cdecl)]
        private static extern int terraria_show_keyboard(
            [MarshalAs(UnmanagedType.LPUTF8Str)] string title,
            [MarshalAs(UnmanagedType.LPUTF8Str)] string description,
            [MarshalAs(UnmanagedType.LPUTF8Str)] string initial,
            int password, [Out] byte[] result, uint capacity, out uint error);

        internal static IAsyncResult Begin<T>(Func<Task<T>> operation, AsyncCallback callback, object state)
        {
            if (Microsoft.Xna.Framework.GamerServices.Guide.IsVisible)
                throw new Microsoft.Xna.Framework.GamerServices.GuideAlreadyVisibleException();
            Microsoft.Xna.Framework.GamerServices.Guide.IsVisible = true;
            var result = new TaskCompletionSource<T>(state);
            Task<T> pending;
            try { pending = operation(); }
            catch
            {
                Microsoft.Xna.Framework.GamerServices.Guide.IsVisible = false;
                throw;
            }
            void Complete()
            {
                if (pending.IsCanceled) result.SetCanceled();
                else if (pending.IsFaulted) result.SetException(pending.Exception.InnerExceptions);
                else result.SetResult(pending.Result);
                callback?.Invoke(result.Task);
            }
            if (pending.IsCompleted) Complete();
            else pending.GetAwaiter().OnCompleted(Complete);
            return result.Task;
        }

        internal static Task<string> ShowKeyboard(string heading, string description, string initial, bool password)
        {
            var output = new byte[2048];
            int status = terraria_show_keyboard(heading, description, initial, password ? 1 : 0,
                                                 output, (uint)output.Length, out uint error);
            // The native bridge distinguishes cancellation from a failed applet.
            if (status == 0)
                return Task.FromResult<string>(null);
            if (status != 1)
                throw new InvalidOperationException($"Horizon keyboard failed: 0x{error:X8}");
            int end = Array.IndexOf(output, (byte)0);
            if (end < 0)
                throw new InvalidOperationException("Horizon keyboard returned an unterminated string");
            return Task.FromResult(Encoding.UTF8.GetString(output, 0, end));
        }

        internal static Task<int?> ShowMessage(string heading, string contents, List<string> options,
                                               int focusButton = 0, PlayerIndex controller = PlayerIndex.One)
        {
            if (message != null)
                throw new Microsoft.Xna.Framework.GamerServices.GuideAlreadyVisibleException();
            if (options.Count < 1 || options.Count > 3 || focusButton < 0 || focusButton >= options.Count)
                throw new ArgumentException("A dialog needs one to three choices and a valid focus index");
            title = heading;
            text = contents;
            buttons = new List<string>(options);
            selected = focusButton;
            player = controller;
            previous = GamePad.GetState(player);
            message = new TaskCompletionSource<int?>();
            return message.Task;
        }

        internal static void Cancel(PlayerIndex controller)
        {
            if (message == null || player != controller)
                return;
            var pending = message;
            message = null;
            pending.SetResult(null);
        }

        internal static void Update(bool active)
        {
            if (message == null || !active)
                return;
            var current = GamePad.GetState(player);
            bool Pressed(Buttons button) => current.IsButtonDown(button) && previous.IsButtonUp(button);
            if (Pressed(Buttons.DPadUp) || Pressed(Buttons.DPadLeft))
                selected = (selected + buttons.Count - 1) % buttons.Count;
            if (Pressed(Buttons.DPadDown) || Pressed(Buttons.DPadRight))
                selected = (selected + 1) % buttons.Count;
            int? choice = null;
            bool complete = false;
            if (Pressed(Buttons.A)) { choice = selected; complete = true; }
            else if (Pressed(Buttons.B)) { complete = true; }
            previous = current;
            if (complete)
            {
                var pending = message;
                message = null;
                pending.SetResult(choice);
            }
        }

        internal static void Draw()
        {
            if (message == null)
                return;
            var font = UI.BoldSmallFont;
            if (font == null || Main.WhiteTexture == null)
                throw new InvalidOperationException("A game dialog was requested before UI content loaded");
            float scale = Math.Min(Main.ResolutionWidth / 960f, Main.ResolutionHeight / 540f);
            float width = Main.ResolutionWidth - 96 * scale;
            string wrapped = Wrap(font, title + "\n\n" + text, width - 48 * scale, scale);
            float height = font.MeasureString(wrapped).Y * scale + (buttons.Count + 2) * font.LineSpacing * scale + 48 * scale;
            float y = Math.Max(24 * scale, (Main.ResolutionHeight - height) / 2);
            var batch = Main.SpriteBatch;
            batch.Begin();
            batch.Draw(Main.WhiteTexture, new Rectangle(0, 0, Main.ResolutionWidth, Main.ResolutionHeight), Color.Black * 0.7f);
            Main.DrawRect(new Rectangle((int)(48 * scale), (int)y, (int)width, (int)height), new Color(24, 24, 48, 255));
            var position = new Vector2(72 * scale, y + 24 * scale);
            batch.DrawString(font, wrapped, position, Color.White, 0, Vector2.Zero, scale, SpriteEffects.None, 0);
            position.Y += font.MeasureString(wrapped).Y * scale + font.LineSpacing * scale;
            for (int i = 0; i < buttons.Count; ++i)
            {
                batch.DrawString(font, (i == selected ? "> " : "  ") + buttons[i], position,
                                 i == selected ? Color.Yellow : Color.White, 0, Vector2.Zero, scale, SpriteEffects.None, 0);
                position.Y += font.LineSpacing * scale;
            }
            batch.End();
        }

        private static string Wrap(SpriteFont font, string value, float width, float scale)
        {
            var result = new StringBuilder();
            foreach (string paragraph in value.Replace("\r", "").Split('\n'))
            {
                string line = "";
                foreach (string word in paragraph.Split(' '))
                {
                    string candidate = line.Length == 0 ? word : line + " " + word;
                    if (line.Length > 0 && font.MeasureString(candidate).X * scale > width)
                    {
                        result.AppendLine(line);
                        line = word;
                    }
                    else line = candidate;
                }
                result.AppendLine(line);
            }
            return result.ToString().TrimEnd('\r', '\n');
        }
    }
}
