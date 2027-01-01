// The microphone for the small panel: one question after the keys or the button, or, when the owner turned it on, every sentence
// until one begins with the Ghost's name. Sound is kept in memory only, goes to the companion on this PC, and is then forgotten.
using System; using Microsoft.Win32; using System.Collections.Generic; using System.IO; using System.Linq; using System.Runtime.InteropServices; using System.Threading; using System.Threading.Tasks;

/// The PC's usual microphone, in pieces of a twentieth of a second: 16000 samples a second, 16 bits, one channel.
sealed class Mic : IDisposable {
    public const int Piece = 1600, Pieces = 40; public static string Pretend;      // a .wav in the same format, for tests without a microphone
    [StructLayout(LayoutKind.Sequential, Pack = 1)] struct Format { public short tag, channels; public int rate, bytes; public short block, bits, extra; }
    [StructLayout(LayoutKind.Sequential)] struct Header { public IntPtr data; public int size, got; public IntPtr user; public int flags, loops; public IntPtr next, reserved; }
    [DllImport("winmm.dll")] static extern int waveInGetNumDevs(); [DllImport("winmm.dll")] static extern int waveInOpen(out IntPtr h, IntPtr device, ref Format f, IntPtr call, IntPtr with, int how);
    [DllImport("winmm.dll")] static extern int waveInPrepareHeader(IntPtr h, IntPtr head, int size); [DllImport("winmm.dll")] static extern int waveInUnprepareHeader(IntPtr h, IntPtr head, int size); [DllImport("winmm.dll")] static extern int waveInAddBuffer(IntPtr h, IntPtr head, int size);
    [DllImport("winmm.dll", CharSet = CharSet.Unicode, EntryPoint = "waveInGetDevCapsW")] static extern int waveInGetDevCaps(IntPtr device, ref Caps c, int size); [DllImport("winmm.dll", EntryPoint = "waveInMessage")] static extern int Size1(IntPtr device, int what, out int size, IntPtr none); [DllImport("winmm.dll", EntryPoint = "waveInMessage")] static extern int Id(IntPtr device, int what, [Out] byte[] id, IntPtr size);
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode, Pack = 1)] struct Caps { public short maker, product; public int version; [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)] public string name; public int formats; public short channels, reserved; }
    public static string Chosen = "";                                           // the name of the one to use, "" for the one Windows uses
    /// The name as Windows shows it. The old sound functions cut it after 31 letters, so the rest comes from the registry.
    static string Name(int i) {
        var c = new Caps(); if (waveInGetDevCaps(new IntPtr(i), ref c, Marshal.SizeOf(typeof(Caps))) != 0) return ""; int n; if (Size1(new IntPtr(i), 0x812, out n, IntPtr.Zero) != 0 || n < 40) return c.name; var b = new byte[n]; if (Id(new IntPtr(i), 0x811, b, new IntPtr(n)) != 0) return c.name;
        var id = System.Text.Encoding.Unicode.GetString(b).TrimEnd('\0'); using (var k = Registry.LocalMachine.OpenSubKey("SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\MMDevices\\Audio\\Capture\\" + id.Substring(id.LastIndexOf('{')) + "\\Properties")) {
            var kind = k == null ? null : k.GetValue("{a45c254e-df1c-4efd-8020-67d146a850e0},2") as string; var of = k == null ? null : k.GetValue("{b3f8fa53-0004-438e-9003-51a46e139bfc},6") as string; return kind == null || of == null ? c.name : kind + " (" + of + ")"; }
    }
    /// every microphone, the one Windows uses first
    public static List<string> All() { var all = new List<string>(); try { for (var i = 0; i < waveInGetNumDevs(); i++) { var n = Name(i); if (n != "") all.Add(n); } } catch (Exception e) when (e is System.Security.SecurityException || e is UnauthorizedAccessException || e is ArgumentException) { } return all; }
    public readonly string Used; DateTime heard = DateTime.UtcNow;
    [DllImport("winmm.dll")] static extern int waveInStart(IntPtr h); [DllImport("winmm.dll")] static extern int waveInReset(IntPtr h); [DllImport("winmm.dll")] static extern int waveInClose(IntPtr h);
    static readonly int Size = Marshal.SizeOf(typeof(Header)), Flags = (int)Marshal.OffsetOf(typeof(Header), "flags"), Got = (int)Marshal.OffsetOf(typeof(Header), "got");
    IntPtr h, memory; int turn; readonly byte[] file; int at; static DateTime from;
    static Format Ours { get { return new Format { tag = 1, channels = 1, rate = 16000, bytes = 32000, block = 2, bits = 16 }; } }
    /// whether a microphone can give this kind of sound, without opening it
    public static bool Fits() { IntPtr x; var f = Ours; return waveInGetNumDevs() > 0 && waveInOpen(out x, new IntPtr(-1), ref f, IntPtr.Zero, IntPtr.Zero, 1) == 0; }
    public Mic() {
        if (Pretend != null) { file = File.ReadAllBytes(Pretend).Skip(44).ToArray(); if (from == default(DateTime)) from = DateTime.UtcNow; at = (int)((DateTime.UtcNow - from).TotalMilliseconds / 50); return; }      // like a real one, it does not wait for who listens
        var names = All(); var pick = names.IndexOf(Chosen); Used = pick >= 0 ? Chosen : names.FirstOrDefault() ?? "";      // gone for now, like a wireless headset: the one Windows uses
        if (waveInGetNumDevs() == 0) throw new IOException("No microphone was found on this PC.");
        var f = Ours; if (waveInOpen(out h, new IntPtr(pick), ref f, IntPtr.Zero, IntPtr.Zero, pick < 0 ? 0 : 4) != 0) { h = IntPtr.Zero; throw new IOException("Windows does not let Ghostlight use the microphone. Look in the Windows settings under Privacy, Microphone."); }
        memory = Marshal.AllocHGlobal((Size + Piece) * Pieces);
        for (var i = 0; i < Pieces; i++) { Marshal.StructureToPtr(new Header { data = memory + Size * Pieces + Piece * i, size = Piece }, memory + Size * i, false); waveInPrepareHeader(h, memory + Size * i, Size); waveInAddBuffer(h, memory + Size * i, Size); }
        if (waveInStart(h) != 0) { Dispose(); throw new IOException("Windows does not let Ghostlight use the microphone. Look in the Windows settings under Privacy, Microphone."); }
    }
    /// the next piece, or null when it is not there yet
    public byte[] Next() {
        var b = new byte[Piece];
        if (file != null) { if ((DateTime.UtcNow - from).TotalMilliseconds < at * 50) return null; var n = Math.Min(Piece, file.Length - at * Piece); if (n > 0) Array.Copy(file, at * Piece, b, 0, n); at++; return b; }
        var head = memory + Size * turn; if (h == IntPtr.Zero || (Marshal.ReadInt32(head, Flags) & 1) == 0) { if ((DateTime.UtcNow - heard).TotalSeconds > 4) throw new IOException("The microphone stopped. Is it still connected?"); return null; } heard = DateTime.UtcNow;
        Marshal.Copy(memory + Size * Pieces + Piece * turn, b, 0, Math.Min(Piece, Marshal.ReadInt32(head, Got))); waveInAddBuffer(h, head, Size); turn = (turn + 1) % Pieces; return b;
    }
    public void Dispose() { if (h == IntPtr.Zero) return; waveInReset(h); for (var i = 0; i < Pieces; i++) waveInUnprepareHeader(h, memory + Size * i, Size); waveInClose(h); h = IntPtr.Zero; Marshal.FreeHGlobal(memory); }
    public static double Loud(byte[] b) { double s = 0; for (var i = 0; i < b.Length; i += 2) { double v = BitConverter.ToInt16(b, i) / 32768.0; s += v * v; } return Math.Sqrt(s / (b.Length / 2)); }
}

/// Tells speech from the room: clearly louder than the quietest it heard lately.
sealed class Room { double floor = 1; public bool Speech(double v) { floor = Math.Min(floor * 1.02, Math.Max(v, .0006)); return v > Math.Max(.003, floor * 3); } }

static class Ear {
    /// One question: ends by itself a second after the last word, after 7 seconds without any, or after 15 seconds.
    /// The Ghost blips at the start. Half a second is therefore kept but does not count as somebody speaking, unless it goes on for longer than a blip.
    public static Task<byte[]> Question(Action<string, double> end, Func<bool> enough, Action<double> level) {
        return Task.Run(() => {
            using (var mic = new Mic()) using (var all = new MemoryStream()) {
                var room = new Room(); double most = 0; int n = 0, talked = 0, early = 0, last = 0;
                while (!enough() && n < 300 && !((talked > 4 || early > 9) && n - last > 22) && !(talked == 0 && n > 140)) { var b = mic.Next(); if (b == null) { Thread.Sleep(10); continue; } n++; all.Write(b, 0, b.Length); var v = Mic.Loud(b); most = Math.Max(most, v); if (room.Speech(v)) { if (n > 12) talked++; else early++; last = n; } level(v); }
                end(mic.Used, most); return all.ToArray();
            }
        });
    }
    /// Every sentence of half a second to ten seconds, one after the other, until told to stop. What was said during pause() is dropped.
    public static Task Always(Func<bool> stop, Func<bool> pause, Func<byte[], Task> said) {
        return Task.Run(async () => {
            using (var mic = new Mic()) {
                var room = new Room(); var before = new Queue<byte[]>(); var now = new List<byte[]>(); int talked = 0, quiet = 0;
                while (!stop()) {
                    var b = mic.Next(); if (b == null) { await Task.Delay(25); continue; }
                    var speech = room.Speech(Mic.Loud(b)); if (pause()) { now.Clear(); before.Clear(); talked = 0; continue; }
                    if (now.Count == 0) { before.Enqueue(b); if (before.Count > 8) before.Dequeue(); if (!speech) { talked = 0; continue; } if (++talked < 2) continue; now.AddRange(before); before.Clear(); quiet = 0; continue; }
                    now.Add(b); if (speech) { talked++; quiet = 0; } else quiet++;
                    if (quiet < 11) { if (now.Count > 1200) now.RemoveRange(200, now.Count - 200); continue; }
                    var fits = talked >= 5 && now.Count <= 200 + 11; var sound = now.SelectMany(x => x).ToArray(); now.Clear(); talked = 0; if (fits) await said(sound);
                }
            }
        });
    }
}
