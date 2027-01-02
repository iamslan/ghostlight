// The engine of the Ghostlight app: no windows here. Everything mirrors install/package.py, install/install.py and tools/ghostota.py.
using System; using System.Collections.Generic; using System.IO; using System.Linq; using System.Net; using System.Net.NetworkInformation; using System.Net.Sockets;
using System.Security.Cryptography; using System.Text; using System.Text.RegularExpressions; using System.Threading; using System.Threading.Tasks;

public class Friendly : Exception, Friendly2 { public string Plain { get { return Text.Key; } } public readonly Msg Text; public Friendly(Msg m) : base(m.ToString()) { Text = m; } }      // a message meant for the person using the app

public static class Bytes {
    static readonly uint[] table = Enumerable.Range(0, 256).Select(i => { uint c = (uint)i; for (int k = 0; k < 8; k++) c = (c & 1) != 0 ? 0xEDB88320 ^ (c >> 1) : c >> 1; return c; }).ToArray();
    public static uint Crc(byte[] b, int from = 0, int n = -1) { uint c = ~0u; if (n < 0) n = b.Length - from; for (int i = from; i < from + n; i++) c = table[(c ^ b[i]) & 255] ^ (c >> 8); return ~c; }
    public static void Put(byte[] b, int at, uint v) { for (int i = 0; i < 4; i++) b[at + i] = (byte)(v >> 8 * i); }
    public static byte[] Join(params byte[][] p) { return p.SelectMany(x => x).ToArray(); }
    public static byte[] Random(int n) { var b = new byte[n]; using (var r = RandomNumberGenerator.Create()) r.GetBytes(b); return b; }
    public static byte[] Sha1(byte[] b) { using (var h = SHA1.Create()) return h.ComputeHash(b); }
    public static byte[] Sha256(byte[] b) { using (var h = SHA256.Create()) return h.ComputeHash(b); }
    public static byte[] Mac(byte[] key, params byte[][] p) { using (var h = new HMACSHA256(key)) return h.ComputeHash(Join(p)); }
    public static byte[] Hex(string s) { return Enumerable.Range(0, s.Length / 2).Select(i => Convert.ToByte(s.Substring(2 * i, 2), 16)).ToArray(); }
    public static string Hex(byte[] b) { return string.Concat(b.Select(x => x.ToString("x2"))); }
    public static string EasyPassword(int n) { const string a = "abcdefghjkmnpqrstuvwxyz23456789"; var s = new StringBuilder(); while (s.Length < n) foreach (var b in Random(32)) if (b < 248 && s.Length < n) s.Append(a[b % 31]); return s.ToString(); }
}

/// LZMA with single bytes only: small to write, and enough for the 8 KB of settings. The firmware part was packed on the build PC.
public class Lzma {
    ulong low; uint range = ~0u; byte cache; long pending = 1; readonly MemoryStream o = new MemoryStream();
    void Shift() { if (low < 0xFF000000 || low > 0xFFFFFFFF) { byte c = cache; do { o.WriteByte((byte)(c + (byte)(low >> 32))); c = 0xFF; } while (--pending != 0); cache = (byte)(low >> 24); } pending++; low = (low & 0x00FFFFFF) << 8; }
    void Bit(ushort[] p, int i, int bit) {
        uint bound = (range >> 11) * p[i];
        if (bit == 0) { range = bound; p[i] += (ushort)((2048 - p[i]) >> 5); } else { low += bound; range -= bound; p[i] -= (ushort)(p[i] >> 5); }
        while (range < 1u << 24) { range <<= 8; Shift(); }
    }
    public static byte[] Pack(byte[] d) {
        var z = new Lzma(); var match = Enumerable.Repeat((ushort)1024, 4).ToArray(); var lit = Enumerable.Repeat((ushort)1024, 8 * 768).ToArray(); int before = 0;
        for (int i = 0; i < d.Length; i++) { z.Bit(match, i & 3, 0); int m = 1; for (int k = 7; k >= 0; k--) { int b = d[i] >> k & 1; z.Bit(lit, (before >> 5) * 768 + m, b); m = m << 1 | b; } before = d[i]; }
        for (int i = 0; i < 5; i++) z.Shift();
        var head = new byte[13]; head[0] = 0x5D; Bytes.Put(head, 1, 0x4000); Bytes.Put(head, 5, (uint)d.Length); return Bytes.Join(head, z.o.ToArray());
    }
}

public static class Package {
    const int Settings = 0x264000, Loader = 0x79000, Head = 8 + 4 * 32, StageRoom = 0x3EF000 - 0x266000;
    public static string WifiProblem(string name, string pass) {
        int n = Encoding.UTF8.GetByteCount(name), p = Encoding.UTF8.GetByteCount(pass);
        return n < 1 ? "Type the name of your Wi-Fi." : n > 32 ? "That Wi-Fi name is too long." : p < 8 ? "A Wi-Fi password has at least 8 characters." : p > 63 ? "That password is too long." : (name + pass).Contains('\0') ? "That contains a character the Ghost cannot store." : null;
    }
    static byte[] SettingsBlock(string name, string pass, byte[] key) {
        if (WifiProblem(name, pass) != null || key.Length != 16) throw new Friendly(WifiProblem(name, pass) ?? "The key is damaged.");
        var b = new byte[512]; Bytes.Put(b, 0, 0x31434847); Bytes.Put(b, 4, 1); Encoding.UTF8.GetBytes(name).CopyTo(b, 8); Encoding.UTF8.GetBytes(pass).CopyTo(b, 41); key.CopyTo(b, 106); b[122] = 50; Bytes.Put(b, 508, Bytes.Crc(b, 0, 508)); return b;
    }
    /// firmwarePart: loader and firmware, already packed (see build.py)
    public static byte[] Build(byte[] firmwarePart, string name, string pass, byte[] key) {
        var sector = Enumerable.Repeat((byte)0xFF, 4096).ToArray(); SettingsBlock(name, pass, key).CopyTo(sector, 0);
        var parts = new[] { new { at = Settings, z = Lzma.Pack(Bytes.Join(sector, sector)), room = 0x2000 }, new { at = Loader, z = firmwarePart, room = 0x170000 - Loader } };     // the big part last: see package.py
        var head = new byte[Head]; Bytes.Put(head, 0, 0x004D4D4D); Bytes.Put(head, 4, (uint)parts.Length); var body = new List<byte>(); int h = 8;
        foreach (var p in parts) {
            int at = Head + 20 + body.Count; foreach (var v in new[] { at, p.at, p.z.Length, p.room, at + p.z.Length, 20, 1 }) { Bytes.Put(head, h, (uint)v); h += 4; }
            h += 4; body.AddRange(p.z); body.AddRange(Bytes.Sha1(p.z));
        }
        var all = Bytes.Join(head, Bytes.Sha1(head), body.ToArray()); if (all.Length > StageRoom) throw new Friendly("The package is too large."); return all;
    }
}

/// Answers in place of the old update server, to the Ghost only.
public class UpdateServer : IDisposable {
    public const string Host = "d10u8i6su6clvi.cloudfront.net"; TcpListener l; readonly byte[] image; int talked; volatile bool stop;
    public readonly TaskCompletionSource<bool> Asked = new TaskCompletionSource<bool>(), Done = new TaskCompletionSource<bool>(); public volatile int Sent; public int Size { get { return image.Length; } } public int Port { get { return ((IPEndPoint)l.LocalEndpoint).Port; } }
    public UpdateServer(IPAddress a, int port, byte[] image) { this.image = image; l = new TcpListener(a, port); l.Start(); Task.Run((Action)Run); }
    /// After the hotspot was closed and opened again, its address is a new one to Windows: listen on it once more.
    public async Task Reopen(int seconds = 20) {
        var at = (IPEndPoint)l.LocalEndpoint; l.Stop();
        for (var end = DateTime.UtcNow.AddSeconds(seconds); !stop; await Task.Delay(250)) try { var n = new TcpListener(at); n.Start(); l = n; Log.Write("Answering again."); return; } catch (SocketException e) { if (DateTime.UtcNow > end) { Log.Write("Cannot answer any more: " + e.SocketErrorCode); return; } }
    }
    public static bool CanUse(IPAddress a) { var t = new TcpListener(a, 0); try { t.Start(); return true; } catch (SocketException) { return false; } finally { t.Stop(); } }
    /// The hotspot's address can go away for some seconds: only then try again. A port that is really taken fails at once.
    public static async Task<UpdateServer> Open(IPAddress a, int port, byte[] image, int seconds = 20) {
        for (var end = DateTime.UtcNow.AddSeconds(seconds); ; await Task.Delay(250)) try { return new UpdateServer(a, port, image); } catch (SocketException e) { if (e.SocketErrorCode != SocketError.AddressNotAvailable || DateTime.UtcNow > end) throw; }
    }
    void Run() { while (!stop) try { var c = l.AcceptTcpClient(); Task.Run(() => { try { using (c) Serve(c); } catch (IOException) { } catch (SocketException) { } catch (ObjectDisposedException) { } }); } catch (SocketException) { if (stop) return; Thread.Sleep(100); } catch (ObjectDisposedException) { if (stop) return; Thread.Sleep(100); } catch (InvalidOperationException) { if (stop) return; Thread.Sleep(100); } }
    void Serve(TcpClient c) {
        var s = c.GetStream(); s.ReadTimeout = s.WriteTimeout = 60000; var b = new StringBuilder();
        while (b.Length < 8192 && !b.ToString().EndsWith("\r\n\r\n")) { int x = s.ReadByte(); if (x < 0) return; b.Append((char)x); }
        var first = b.ToString().Split('\r')[0].Split(' '); var host = Regex.Match(b.ToString(), @"\r\nHost:\s*([^\s:]+)", RegexOptions.IgnoreCase).Groups[1].Value; var path = first.Length > 1 ? first[1].Split('?')[0] : "";
        if (Interlocked.Increment(ref talked) <= 30) Log.Write("Asked over the web port: " + (host == Host ? first[0] + " " + path : "something for another address"));
        if (first[0] != "GET" || host != Host) { Reply(s, 404, new byte[0], false); return; }
        if (path == "/latest/version.txt") { Reply(s, 200, Encoding.ASCII.GetBytes("9.999"), false); Asked.TrySetResult(true); }      // newer than any original
        else if (path == "/latest/image.bin" || path == "/requested/image.bin") { Asked.TrySetResult(true); try { Reply(s, 200, image, true); } finally { Log.Write("Sent " + Sent + " of " + image.Length + " bytes"); } Done.TrySetResult(true); }
        else Reply(s, 404, new byte[0], false);
    }
    void Reply(NetworkStream s, int code, byte[] d, bool count) {
        var h = Encoding.ASCII.GetBytes(string.Format("HTTP/1.1 {0} {1}\r\nContent-Type: application/octet-stream\r\nContent-Length: {2}\r\nConnection: close\r\n\r\n", code, code == 200 ? "OK" : "Not Found", d.Length)); s.Write(h, 0, h.Length);
        for (int i = 0; i < d.Length; i += 4096) { int n = Math.Min(4096, d.Length - i); s.Write(d, i, n); if (count) Sent = i + n; }
        s.Flush(); s.Socket().Shutdown(SocketShutdown.Send); var end = DateTime.UtcNow.AddSeconds(20); var junk = new byte[256]; s.ReadTimeout = 20000;      // let the last bytes arrive before closing
        try { while (DateTime.UtcNow < end && s.Read(junk, 0, 256) > 0) { } } catch (IOException) { }
    }
    public void Dispose() { stop = true; l.Stop(); }
}
static class SocketHelp { public static Socket Socket(this NetworkStream s) { return (Socket)typeof(NetworkStream).GetProperty("Socket", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance).GetValue(s); } }

public class Found { public string Ip, Version; public uint Crc; }

/// Talks to a Ghost that runs Ghostlight.
public class GhostLink : IDisposable {
    public const int Max = 0xF3000 - 512; readonly TcpClient c = new TcpClient(); readonly NetworkStream s; public readonly Found Who; readonly byte[] nonce;
    public GhostLink(string ip, int port = 4647, int ms = 5000) {
        try {
            // Small packets, for weak links: see connect() in tools/ghostota.py. 76 = IP_USER_MTU.
            c.NoDelay = true; try { c.Client.SetSocketOption(SocketOptionLevel.IP, (SocketOptionName)76, 576); } catch (SocketException) { }
            if (!c.ConnectAsync(ip, port).Wait(ms)) throw new IOException("no answer"); s = c.GetStream(); s.ReadTimeout = s.WriteTimeout = Math.Max(ms, 3000); var w = Line().Split(' ');
            if (w.Length != 4 || w[0] != "GHOST2" || w[3].Length != 32) throw new IOException("not a Ghost"); Who = new Found { Ip = ip, Version = w[1], Crc = Convert.ToUInt32(w[2], 16) }; nonce = Bytes.Hex(w[3]); s.ReadTimeout = s.WriteTimeout = 20000;
        } catch (AggregateException e) { c.Close(); throw new IOException(e.GetBaseException().Message); } catch { c.Close(); throw; }
    }
    string Line() { var b = new StringBuilder(); while (b.Length < 200) { int x = s.ReadByte(); if (x < 0) throw new IOException("the Ghost closed the connection"); if (x == '\n') break; b.Append((char)x); } return b.ToString().Trim(); }
    void Write(byte[] b, int at = 0, int n = -1) { s.Write(b, at, n < 0 ? b.Length : n); }
    /// false: another key belongs to this Ghost
    public bool Send(byte[] key, byte[] code, Action<int> percent) {
        code = Pad(code); var h = new byte[4]; Bytes.Put(h, 0, (uint)code.Length); h = Bytes.Join(h, Bytes.Sha256(code)); Write(Bytes.Join(Encoding.ASCII.GetBytes("GHUP"), h, Bytes.Mac(key, Encoding.ASCII.GetBytes("ghost-update-1"), nonce, h)));
        var r = Line(); if (r.Contains("wrong key")) return false; if (r != "OK") throw new Friendly(Lang.F("The Ghost refused the firmware: {0}", r));
        int i = 0, n = 4096 - 512; r = "+";
        while (i < code.Length && r == "+") { int k = Math.Min(n, code.Length - i); Write(code, i, k); i += k; n = 4096; r = Line(); percent(100 * i / code.Length); }
        if (r != "DONE") throw new IOException("The Ghost stopped: " + r); return true;
    }
    public bool NewWifi(byte[] key, string name, string pass) {
        var plain = new byte[98]; Encoding.UTF8.GetBytes(name).CopyTo(plain, 0); Encoding.UTF8.GetBytes(pass).CopyTo(plain, 33);
        for (int i = 0; i < 98; i++) if (i % 32 == 0) { var pad = Bytes.Mac(key, Encoding.ASCII.GetBytes("ghost-wifi-x"), nonce, new[] { (byte)(i / 32) }); for (int k = 0; k < 32 && i + k < 98; k++) plain[i + k] ^= pad[k]; }
        Write(Bytes.Join(Encoding.ASCII.GetBytes("GHWF"), plain, Bytes.Mac(key, Encoding.ASCII.GetBytes("ghost-wifi-1"), nonce, plain))); var r = Line(); if (r.Contains("wrong key")) return false; if (r != "DONE") throw new Friendly(Lang.F("The Ghost refused the Wi-Fi details: {0}", r)); return true;
    }
    public const string NewKeyPassword = "ghostlight-new-key";
    /// A new key for an owner who lost it. null: this Ghost is not offering one (its switch was not slid six times).
    public byte[] NewKey(Action<byte[]> keep) {
        Write(Bytes.Join(Encoding.ASCII.GetBytes("GHNK"), new byte[68])); var r = Line(); if (!r.StartsWith("KEY ") || r.Length != 36) return null; var key = Bytes.Hex(r.Substring(4)); keep(key); Write(Encoding.ASCII.GetBytes("KEPT")); if (Line() != "DONE") throw new IOException("no answer"); return key;
    }
    public static byte[] Pad(byte[] code) { return Bytes.Join(code, Enumerable.Repeat((byte)0xFF, -code.Length & 15).ToArray()); }
    public static string SetupPassword(byte[] key) { return Bytes.Hex(Bytes.Mac(key, Encoding.ASCII.GetBytes("ghost-setup-net"))).Substring(0, 16); }
    public void Dispose() { c.Close(); }

    /// What is wrong with a firmware file, or null. 'risky' = it would run, but could lock its owner out.
    public static string FileProblem(byte[] f, byte[] ours, out bool risky) {
        risky = false;
        if (f.Length > Max) return "This file is too large to be Ghost firmware. Is it a full memory copy?";
        if (f.Length < 4096 || !f.Take(4).SequenceEqual(ours.Take(4))) return "This is not Ghost firmware. Choose the file ghost.bin that build.py made.";
        var t = Encoding.GetEncoding(28591).GetString(f); if (!t.Contains("GHOST2 ")) { risky = true; return "This firmware cannot receive updates over Wi-Fi. After this, only opening the Ghost could change it again."; }
        return null;
    }
}

public static class Finder {
    public static int Port = 4647;
    static Found Try(string ip, int ms) { try { using (var g = new GhostLink(ip, Port, ms)) return g.Who; } catch (Exception) { return null; } }
    public static async Task<Found> Look(TimeSpan time, CancellationToken stop, string known = null, IEnumerable<string> only = null, uint? crc = null, ICollection<string> except = null) {
        var end = DateTime.UtcNow + time;
        do {
            var found = known == null ? null : await Many(new[] { known }, 3000, stop); if (Good(found, crc)) return found;
            found = await Many((only ?? Neighbours()).Where(ip => except == null || !except.Contains(ip)), 1500, stop); if (Good(found, crc)) return found;
            await Task.Delay(1000, stop);
        } while (DateTime.UtcNow < end); return null;
    }
    static bool Good(Found f, uint? crc) { return f != null && (crc == null || f.Crc == crc); }
    static async Task<Found> Many(IEnumerable<string> ips, int ms, CancellationToken stop) {
        Found hit = null; using (var gate = new SemaphoreSlim(128)) {
            var all = new List<Task>(); foreach (var ip in ips) { if (hit != null) break; await gate.WaitAsync(stop); all.Add(Task.Factory.StartNew(() => { try { if (hit == null) { var f = Knock(ip, ms) ? Try(ip, Math.Max(ms, 3000)) : null; if (f != null) hit = f; } } finally { gate.Release(); } }, TaskCreationOptions.LongRunning)); }
            await Task.WhenAll(all); } return hit;
    }
    static bool Knock(string ip, int ms) { using (var s = new Socket(AddressFamily.InterNetwork, SocketType.Stream, ProtocolType.Tcp)) try { var r = s.BeginConnect(ip, Port, null, null); return r.AsyncWaitHandle.WaitOne(ms) && s.Connected; } catch (SocketException) { return false; } }
    static List<UnicastIPAddressInformation> Mine() { return NetworkInterface.GetAllNetworkInterfaces().Where(n => n.OperationalStatus == OperationalStatus.Up && n.GetIPProperties().GatewayAddresses.Any(g => g.Address.AddressFamily == AddressFamily.InterNetwork && !g.Address.Equals(IPAddress.Any))).SelectMany(n => n.GetIPProperties().UnicastAddresses).Where(a => a.Address.AddressFamily == AddressFamily.InterNetwork).ToList(); }
    /// Every address of the home network, if it has the size of one.
    static List<string> Neighbours() {
        var r = new List<string>(); foreach (var a in Mine()) { if (a.PrefixLength < 20 || a.PrefixLength > 30) continue; uint me = Num(a.Address), n = 1u << (32 - a.PrefixLength), net = me & ~(n - 1); for (uint i = 1; i < n - 1; i++) if (net + i != me) r.Add(string.Join(".", new[] { 24, 16, 8, 0 }.Select(k => (net + i >> k & 255).ToString()))); } return r;
    }
    static uint Num(IPAddress a) { var b = a.GetAddressBytes(); return (uint)(b[0] << 24 | b[1] << 16 | b[2] << 8 | b[3]); }
}

/// The keys of this person's Ghosts. Whoever has a key can put any firmware on that Ghost.
public class Keys {
    public readonly string File; public Keys(string file) { File = file; }
    public class Ghost { public byte[] Key; public string Ip; }
    public List<Ghost> All() { return System.IO.File.Exists(File) ? Read(System.IO.File.ReadAllText(File)) : new List<Ghost>(); }
    static List<Ghost> Read(string t) { return Regex.Matches(t, @"\b([0-9a-f]{32})\b(?:[^\d\r\n]*(\d+\.\d+\.\d+\.\d+))?").Cast<Match>().Select(m => new Ghost { Key = Bytes.Hex(m.Groups[1].Value), Ip = m.Groups[2].Success ? m.Groups[2].Value : null }).ToList(); }
    public void Remember(byte[] key, string ip) { var a = All().Where(g => !g.Key.SequenceEqual(key)).ToList(); a.Insert(0, new Ghost { Key = key, Ip = ip }); Save(a); }
    public void Forget(byte[] key) { Save(All().Where(g => !g.Key.SequenceEqual(key)).ToList()); }
    public int Import(string file) { if (new FileInfo(file).Length > 100000) return 0; var n = Read(System.IO.File.ReadAllText(file)); foreach (var g in n) Remember(g.Key, g.Ip); return n.Count; }
    void Save(List<Ghost> a) { Directory.CreateDirectory(Path.GetDirectoryName(File)); var t = File + ".new"; System.IO.File.WriteAllText(t, "Ghostlight keys. Keep this file private: a key lets its holder change that Ghost.\r\n" + string.Concat(a.Select(g => Bytes.Hex(g.Key) + " " + g.Ip + "\r\n"))); if (System.IO.File.Exists(File)) System.IO.File.Replace(t, File, null); else System.IO.File.Move(t, File); }
}
