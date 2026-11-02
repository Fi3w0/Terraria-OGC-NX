using System;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Audio;
using Microsoft.Xna.Framework.Graphics;
using Microsoft.Xna.Framework.Input;

internal static class Program
{
    public static int Main(string[] args)
    {
        if (args.Length == 1 && args[0] == "--verify-managed")
        {
            var vector = Vector2.Normalize(new Vector2(3, 4));
            if (Math.Abs(vector.X - 0.6f) > 0.0001f || Math.Abs(vector.Y - 0.8f) > 0.0001f)
                throw new InvalidOperationException("FNA vector math check failed");
            using var shader = typeof(Game).Assembly.GetManifestResourceStream(
                "Microsoft.Xna.Framework.Graphics.Effect.Resources.SpriteEffect.fxb");
            if (shader == null || shader.Length == 0)
                throw new InvalidOperationException("FNA SpriteEffect resource missing");
            Console.WriteLine("Managed FNA math and shader-resource checks passed; graphics/audio were not run.");
            return 0;
        }
        Environment.SetEnvironmentVariable("FNA_PLATFORM_BACKEND", "SDL2");
        Environment.SetEnvironmentVariable("FNA3D_FORCE_DRIVER", "opengl");
        using var probe = new ProbeGame();
        probe.Run();
        return 0;
    }
}

internal sealed class ProbeGame : Game
{
    private SpriteBatch batch;
    private Texture2D pixel;
    private SoundEffect tone;
    private GamePadState previous;
    private GamePadState current;
    private int frame;

    public ProbeGame()
    {
        new GraphicsDeviceManager(this)
        {
            PreferredBackBufferWidth = 1280,
            PreferredBackBufferHeight = 720,
            SynchronizeWithVerticalRetrace = true,
            IsFullScreen = true
        };
        IsFixedTimeStep = true;
    }

    protected override void LoadContent()
    {
        batch = new SpriteBatch(GraphicsDevice);
        pixel = new Texture2D(GraphicsDevice, 1, 1);
        pixel.SetData(new[] { Color.White });
        var pcm = new byte[4410];
        for (int sample = 0; sample < pcm.Length / 2; ++sample)
        {
            short value = (short)(Math.Sin(sample * 2 * Math.PI * 440 / 22050) * 3000);
            pcm[sample * 2] = (byte)value;
            pcm[sample * 2 + 1] = (byte)(value >> 8);
        }
        tone = new SoundEffect(pcm, 22050, AudioChannels.Mono);
        Console.WriteLine("FNA generated-texture/audio probe loaded; no Terraria assets used.");
    }

    protected override void Update(GameTime gameTime)
    {
        previous = current;
        current = IsActive ? GamePad.GetState(PlayerIndex.One) : default;
        if (current.Buttons.Start == ButtonState.Pressed)
            Exit();
        if (current.Buttons.A == ButtonState.Pressed && previous.Buttons.A == ButtonState.Released)
        {
            if (!tone.Play())
                throw new InvalidOperationException("Generated tone could not start");
        }
        base.Update(gameTime);
    }

    protected override void Draw(GameTime gameTime)
    {
        GraphicsDevice.Clear(Color.Black);
        batch.Begin(SpriteSortMode.Deferred, BlendState.AlphaBlend, SamplerState.PointClamp,
                    DepthStencilState.None, RasterizerState.CullNone);
        batch.Draw(pixel, new Rectangle(0, 0, 426, 80), Color.Red);
        batch.Draw(pixel, new Rectangle(426, 0, 427, 80), Color.Lime);
        batch.Draw(pixel, new Rectangle(853, 0, 427, 80), Color.Blue);
        batch.Draw(pixel, new Rectangle(frame++ % 1248, 680, 32, 20), Color.White);
        for (int stick = 0; stick < 2; ++stick)
        {
            int center = stick == 0 ? 340 : 940;
            Vector2 value = stick == 0 ? current.ThumbSticks.Left : current.ThumbSticks.Right;
            batch.Draw(pixel, new Rectangle(center - 160, 260, 320, 320), Color.DarkGray);
            batch.Draw(pixel, new Rectangle(center + (int)(value.X * 150) - 6,
                                            420 - (int)(value.Y * 150) - 6, 12, 12), Color.White);
        }
        batch.End();
        base.Draw(gameTime);
    }

    protected override void UnloadContent()
    {
        tone?.Dispose();
        pixel?.Dispose();
        batch?.Dispose();
        base.UnloadContent();
    }
}
