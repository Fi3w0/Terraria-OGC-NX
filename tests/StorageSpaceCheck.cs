using System;
using System.IO;
using System.Reflection;
using System.Runtime.Loader;

class StorageSpaceCheck
{
    static void Main(string[] args)
    {
        // Load the pinned Horizon implementation rather than the host's working DriveInfo.
        var context = new AssemblyLoadContext("PinnedDriveInfo", true);
        var assembly = context.LoadFromAssemblyPath(Path.GetFullPath(args[0]));
        var driveType = assembly.GetType("System.IO.DriveInfo", true);
        var drive = Activator.CreateInstance(driveType, new object[] { "/" });
        long oldFree = (long)driveType.GetProperty("AvailableFreeSpace").GetValue(drive);
        if (oldFree != 0) throw new Exception("Pinned DriveInfo no longer reproduces the zero-space bug.");

        var port = typeof(Terraria.Main).Assembly.GetType("Terraria.SwitchPort.StorageSpace", true);
        var query = port.GetMethod("AvailableBytes", BindingFlags.Static | BindingFlags.NonPublic);
        string mode = Environment.GetEnvironmentVariable("STORAGE_TEST_MODE");
        try
        {
            long actual = (long)query.Invoke(null, null);
            long expected = mode == "full" ? 0 : 12L * 1024 * 1024 * 1024;
            if (mode == "error" || actual != expected)
                throw new Exception($"Wrong free space: expected {expected}, got {actual}.");
            Console.WriteLine($"{mode}: pinned DriveInfo={oldFree}, Switch query={actual} bytes.");
        }
        catch (TargetInvocationException error) when (mode == "error" && error.InnerException is IOException)
        {
            Console.WriteLine("Native SD query failure propagates as IOException.");
        }
    }
}
