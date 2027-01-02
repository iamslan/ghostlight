// A pretend PC and a pretend Ghost: "Ghostlight.exe --demo" shows every page without changing anything.
using System; using System.Collections.Generic; using System.IO; using System.Linq; using System.Net; using System.Net.Sockets; using System.Text; using System.Threading; using System.Threading.Tasks;
public class Demo : IPc {
    TcpListener ghost; uint crc = 1; int guests; int runs; public bool Finished; public string[] Home = { "127.0.0.1" };
    public Demo() { Finder.Port = 0; }
    public IPAddress Address { get { return IPAddress.Loopback; } } public int WebPort { get { return 0; } }
    public string HomeWifi() { return "My home Wi-Fi"; } public Msg Problem() { return null; } public string[] Guests() { return Enumerable.Repeat("device", guests).ToArray(); } public Task<bool> Keep() { return Task.FromResult(false); } public string State() { return ""; } public void Describe() { }
    public Task HotspotOn(string n, string p) { return Task.Delay(1500); } public Task HotspotOff() { return Task.Delay(700); } public Task RedirectOn() { return Task.Delay(500); } public Task RedirectOff() { return Task.FromResult(0); }
    /// what the original firmware does once it is on the hotspot
    public void GhostArrives(UpdateServer s) {
        int port = s.Port; Task.Run(async () => { await Task.Delay(9000); guests = 1; await Task.Delay(1500); try { Get(port, "/latest/version.txt"); await Task.Delay(400); Get(port, "/latest/image.bin"); } catch (Exception) { return; } GhostAtHome(); });
    }
    static void Get(int port, string path) { using (var c = new TcpClient("127.0.0.1", port)) { var s = c.GetStream(); var q = Encoding.ASCII.GetBytes("GET " + path + " HTTP/1.1\r\nHost: " + UpdateServer.Host + "\r\n\r\n"); s.Write(q, 0, q.Length); var b = new byte[4096]; while (s.Read(b, 0, b.Length) > 0) Thread.Sleep(12); } }
    public void GhostAtHome() { if (ghost != null) return; ghost = new TcpListener(IPAddress.Loopback, 0); ghost.Start(); Finder.Port = ((IPEndPoint)ghost.LocalEndpoint).Port; Task.Run(() => { while (true) { var c = ghost.AcceptTcpClient(); Task.Run(() => { try { using (c) Talk(c.GetStream()); } catch (IOException) { } }); } }); }
    static void Say(Stream s, string t) { var b = Encoding.ASCII.GetBytes(t); s.Write(b, 0, b.Length); }
    static byte[] Read(Stream s, int n) { var b = new byte[n]; for (int i = 0; i < n;) { int x = s.Read(b, i, n - i); if (x <= 0) throw new IOException(); i += x; } return b; }
    void Talk(Stream s) {
        Say(s, "GHOST2 0.12.0 " + crc.ToString("x8") + " " + new string('0', 32) + "\n"); var what = Encoding.ASCII.GetString(Read(s, 4)); if (what == "GHNK") { Read(s, 68); Say(s, "KEY " + new string('5', 32) + "\n"); Read(s, 4); Say(s, "DONE\n"); return; } if (what == "GHWF") { Read(s, 130); Say(s, "DONE\n"); return; }
        var h = Read(s, 68); int size = BitConverter.ToInt32(h, 0), at = 0, n = 3584; Say(s, "OK\n"); var all = new List<byte>(); while (at < size) { int k = Math.Min(n, size - at); all.AddRange(Read(s, k)); at += k; n = 4096; Thread.Sleep(15); if (at < size) Say(s, "+\n"); } Say(s, "DONE\n"); crc = Bytes.Crc(all.ToArray());
    }
    /// which button the picture tour presses
    public string Press(string title, string[] b) {
        if (title == "Your Ghost runs Ghostlight") { runs++; switch (runs) { case 1: return "Open Ghostlight on this PC"; case 2: return "My key"; case 3: return "Update my Ghost"; case 4: return "Give it another Wi-Fi"; default: Finished = true; return "Update my Ghost"; } }
        if (title == "My key") return "Back";                             // stop at the screen; the Save/Restore dialogs are native and cannot be shown
        if (title == "Update your Ghost" && Finished) return "Back"; return b[0].TrimStart('-');
    }
}
