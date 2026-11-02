// Asset-free GPU check of the real game's NPC.DrawInfo and rectangle helpers.
using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using Terraria;
using GameMain = Terraria.Main;

partial class HealthBarCheck : Game
{
    private readonly GraphicsDeviceManager graphics;

    private HealthBarCheck()
    {
        graphics = new GraphicsDeviceManager(this);
        graphics.PreferredBackBufferWidth = 160;
        graphics.PreferredBackBufferHeight = 128;
    }

    protected override void LoadContent()
    {
        GameMain.SpriteBatch = new SpriteBatch(GraphicsDevice);
        CreateWhiteTexture(); // Generated from the actual LoadingThread initialization.
        // An empty label bypasses font artwork, while keeping the real DrawInfo call.
        UI.SmallFont = (SpriteFont)Activator.CreateInstance(typeof(SpriteFont),
            BindingFlags.Instance | BindingFlags.NonPublic, null,
            new object[] { GameMain.WhiteTexture, new List<Rectangle> { new Rectangle(0, 0, 1, 1) },
                new List<Rectangle> { new Rectangle(0, 0, 1, 1) }, new List<char> { ' ' },
                1, 0f, new List<Vector3> { new Vector3(0, 1, 0) }, (char?)' ' }, null);
    }

    protected override void Draw(GameTime time)
    {
        using var target = new RenderTarget2D(GraphicsDevice, 160, 128, false,
                                              SurfaceFormat.Color, DepthFormat.None);
        GraphicsDevice.SetRenderTarget(target);
        var background = new Color(32, 48, 64);
        GraphicsDevice.Clear(background);
        var view = (WorldView)RuntimeHelpers.GetUninitializedObject(typeof(WorldView));
        view.drawNpcName = new bool[NPC.MaxNumNPCs];
        GameMain.SpriteBatch.Begin();
        foreach (var row in new[] { (100, 0), (50, 32), (10, 64) })
        {
            var npc = new NPC { RealLife = -1, WhoAmI = 0, DisplayName = "", Width = 32,
                Height = 32, LifeMax = 100, Life = row.Item1, HealthBarLife = row.Item1,
                XYWH = new Rectangle(64, row.Item2, 32, 32) };
            npc.DrawInfo(view);
        }
        GameMain.SpriteBatch.End();
        GraphicsDevice.SetRenderTarget(null);
        var pixels = new Color[160 * 128];
        target.GetData(pixels);
        using (var output = File.Create("build/health-bar-check/health-bars.png"))
            target.SaveAsPng(output, 160, 128);
        if (pixels[0] != background)
            throw new Exception("Background readback failed; health-bar results are invalid.");
        // Include both the filled and empty portions: a solid gray rectangle fails.
        var full = pixels[22 * 160 + 64];
        var half = pixels[54 * 160 + 64];
        var low = pixels[86 * 160 + 60];
        var empty = pixels[54 * 160 + 100];
        Console.WriteLine($"Full: {full}; half: {half}; low: {low}; empty: {empty}");
        if (full.G <= full.R + 100 || half.R <= half.B + 40 || half.G <= half.B + 40 ||
            low.R <= low.G + 100 || empty.R >= half.R || empty.G >= half.G)
            throw new Exception("NPC health fill is absent/gray or has the wrong length/color.");
        Console.WriteLine("NPC.DrawInfo: full/half/low health fills and empty region passed.");
        Exit();
    }

    public static void Main()
    {
        using var game = new HealthBarCheck();
        game.Run();
    }
}
