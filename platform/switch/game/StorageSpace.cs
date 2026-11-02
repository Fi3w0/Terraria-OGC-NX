using System.IO;
using System.Runtime.InteropServices;

namespace Terraria.SwitchPort
{
    internal static class StorageSpace
    {
        [DllImport("TerrariaSwitch", CallingConvention = CallingConvention.Cdecl)]
        private static extern int terraria_get_sd_free_space(out long available);

        internal static long AvailableBytes()
        {
            int error = terraria_get_sd_free_space(out long available);
            if (error != 0)
                throw new IOException($"Cannot query SD free space (native errno {error}).");
            return available;
        }
    }
}
