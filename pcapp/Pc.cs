// What the app changes on the PC, and how it puts everything back.
using System; using System.Collections.Generic; using System.Diagnostics; using System.IO; using System.Linq; using System.Net; using System.Net.NetworkInformation; using System.Net.Sockets; using System.Reflection; using System.Runtime.InteropServices; using System.Security.Cryptography; using System.Security.Principal; using System.Text; using System.Threading; using System.Threading.Tasks;
using Microsoft.Win32; using Windows.Foundation; using Windows.Networking.Connectivity; using Windows.Networking.NetworkOperators;

static class Await {      // so that building needs no Windows SDK
    public static async Task<T> AsTask<T>(this IAsyncOperation<T> o) { while (o.Status == AsyncStatus.Started) await Task.Delay(50); return o.GetResults(); }
    public static async Task AsTask(this IAsyncAction o) { while (o.Status == AsyncStatus.Started) await Task.Delay(50); o.GetResults(); }
}
public interface IPc { string HomeWifi(); Msg Problem(); Task HotspotOn(string name, string password); int Guests(); Task HotspotOff(); Task RedirectOn(); Task RedirectOff(); IPAddress Address { get; } int WebPort { get; } }

public class RealPc : IPc {
    static readonly string Dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Ghostlight"), Saved = Path.Combine(Dir, "hotspot.dat");
    public IPAddress Address { get { return IPAddress.Parse("192.168.137.1"); } } public int WebPort { get { return 80; } }
    static NetworkOperatorTetheringManager Manager() {
        var p = NetworkInformation.GetInternetConnectionProfile(); if (p == null) throw new Friendly("Connect this PC to your Wi-Fi or network first. Windows only opens a hotspot while the PC is online.");
        return NetworkOperatorTetheringManager.CreateFromConnectionProfile(p);
    }
    public string HomeWifi() { try { var p = NetworkInformation.GetInternetConnectionProfile(); return p != null && p.IsWlanConnectionProfile ? p.WlanConnectionProfileDetails.GetConnectedSsid() : ""; } catch (Exception) { return ""; } }
    public Msg Problem() {
        try {
            if (!NetworkInterface.GetAllNetworkInterfaces().Any(n => n.NetworkInterfaceType == NetworkInterfaceType.Wireless80211)) return "This PC has no Wi-Fi, or its Wi-Fi is switched off. Switch it on, or use a PC with Wi-Fi.";
            var p = NetworkInformation.GetInternetConnectionProfile(); if (p == null) return "Connect this PC to your Wi-Fi or network first, then try again.";
            switch (NetworkOperatorTetheringManager.GetTetheringCapabilityFromConnectionProfile(p)) {
                case TetheringCapability.Enabled: return null;
                case TetheringCapability.DisabledByGroupPolicy: return "The organization that manages this PC does not allow a hotspot. Use a private PC.";
                case TetheringCapability.DisabledByHardwareLimitation: return "The Wi-Fi of this PC cannot open a hotspot. Use another PC.";
                default: return "Windows does not allow a hotspot on this PC right now. Check that its Wi-Fi is switched on.";
            }
        } catch (Exception e) { return Lang.F("Windows does not say whether it can open a hotspot ({0}).", e.Message); }
    }
    public int Guests() { try { return (int)Manager().ClientCount; } catch (Exception) { return 0; } }
    public async Task HotspotOn(string name, string password) {
        var m = Manager(); var c = m.GetCurrentAccessPointConfiguration();
        if (!File.Exists(Saved)) {
            Directory.CreateDirectory(Dir); bool wait = true; try { wait = NetworkOperatorTetheringManager.IsNoConnectionsTimeoutEnabled(); } catch (Exception) { }
            var t = string.Join("\n", c.Ssid, c.Passphrase, (int)c.Band, wait, m.TetheringOperationalState == TetheringOperationalState.On);
            File.WriteAllBytes(Saved, ProtectedData.Protect(Encoding.UTF8.GetBytes(t), null, DataProtectionScope.CurrentUser));
        }
        if (m.TetheringOperationalState != TetheringOperationalState.Off) await m.StopTetheringAsync().AsTask();
        c.Ssid = name; c.Passphrase = password; c.Band = TetheringWiFiBand.TwoPointFourGigahertz;                          // the Ghost has no 5 GHz
        await m.ConfigureAccessPointAsync(c).AsTask(); try { await NetworkOperatorTetheringManager.DisableNoConnectionsTimeoutAsync().AsTask(); } catch (Exception) { }
        var r = await m.StartTetheringAsync().AsTask(); if (r.Status != TetheringOperationStatus.Success) throw new Friendly(Lang.F("Windows could not open the hotspot ({0}). Switch the PC's Wi-Fi off and on, then try again.", r.Status));
        // Windows shows the address, takes it away again a moment later, and needs some seconds before it can be used: wait until it stays
        var end = DateTime.UtcNow.AddSeconds(45); DateTime? since = null;
        while (DateTime.UtcNow < end) { if (!UpdateServer.CanUse(Address)) since = null; else if (since == null) since = DateTime.UtcNow; else if (DateTime.UtcNow - since > TimeSpan.FromSeconds(3)) return; await Task.Delay(200); }
        throw new Friendly("The hotspot opened, but not with its usual address. Restart the PC and try again.");
    }
    public static bool HotspotLeft { get { return File.Exists(Saved); } }
    public async Task HotspotOff() {
        if (!File.Exists(Saved)) return;
        var o = Encoding.UTF8.GetString(ProtectedData.Unprotect(File.ReadAllBytes(Saved), null, DataProtectionScope.CurrentUser)).Split('\n'); var m = Manager(); var c = m.GetCurrentAccessPointConfiguration();
        if (m.TetheringOperationalState != TetheringOperationalState.Off) await m.StopTetheringAsync().AsTask();
        c.Ssid = o[0]; c.Passphrase = o[1]; c.Band = (TetheringWiFiBand)int.Parse(o[2]); await m.ConfigureAccessPointAsync(c).AsTask();
        if (bool.Parse(o[3])) try { await NetworkOperatorTetheringManager.EnableNoConnectionsTimeoutAsync().AsTask(); } catch (Exception) { }
        if (bool.Parse(o[4])) await m.StartTetheringAsync().AsTask(); File.Delete(Saved);
    }

    // The old update address must lead to this PC. That needs administrator rights, so a second, invisible copy of the app
    // does it. That copy watches this one: whatever happens to this window, it puts the PC back and leaves.
    Process helper; string stopFile;
    public async Task RedirectOn() {
        stopFile = Path.Combine(Path.GetTempPath(), "ghostlight-" + Guid.NewGuid().ToString("N") + ".stop");
        try { helper = Process.Start(new ProcessStartInfo(Assembly.GetExecutingAssembly().Location, "--helper " + Process.GetCurrentProcess().Id + " \"" + stopFile + "\"") { Verb = "runas", UseShellExecute = true, WindowStyle = ProcessWindowStyle.Hidden }); }
        catch (System.ComponentModel.Win32Exception) { throw new Friendly("Windows needs your permission for this step. Try again and choose Yes."); }
        for (int i = 0; i < 60; i++) { if (Helper.Redirected()) return; if (helper.HasExited) break; await Task.Delay(500); }
        throw new Friendly("Windows did not allow the change. A security program may protect this PC's network settings.");
    }
    public async Task RedirectOff() {
        if (helper == null) return; File.WriteAllText(stopFile, ""); for (int i = 0; i < 40 && !helper.HasExited; i++) await Task.Delay(250); try { File.Delete(stopFile); } catch (IOException) { }
        bool ok = helper.HasExited && !Helper.Redirected(); helper = null; if (!ok) throw new Friendly("One Windows setting is not back yet. Close Ghostlight and open it again: it tidies up when it starts.");
    }
}

public static class Helper {
    const string Mark = "# ghostlight-app", Rule = "Ghostlight app", DnsRule = "Ghostlight app DNS", Once = @"SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce"; static readonly string Sys = Environment.GetFolderPath(Environment.SpecialFolder.System);
    static string Hosts { get { return Path.Combine(Sys, @"drivers\etc\hosts"); } }
    [DllImport("dnsapi.dll")] static extern uint DnsFlushResolverCache();
    public static bool Redirected() { try { using (var f = new FileStream(Hosts, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete)) using (var r = new StreamReader(f)) return r.ReadToEnd().Contains(Mark); } catch (IOException) { return false; } }
    public static string Edit(string text, bool on) {
        var keep = text.Split('\n').Where(x => !x.TrimEnd('\r').EndsWith(Mark)).ToArray(); var t = string.Join("\n", keep);
        return on ? (t.Length == 0 || t.EndsWith("\n") ? t : t + "\r\n") + "192.168.137.1\t" + UpdateServer.Host + "\t" + Mark + "\r\n" : t;
    }
    static void Set(bool on) {
        for (int i = 0; ; i++) try { var enc = Encoding.GetEncoding(28591); var old = File.Exists(Hosts) ? File.ReadAllText(Hosts, enc) : ""; var t = Edit(old, on); if (t != old) File.WriteAllText(Hosts, t, enc); break; } catch (IOException) { if (i == 20) throw; Thread.Sleep(250); }
        DnsFlushResolverCache();
    }
    public static void NetshRaw(string a) { using (var p = Process.Start(new ProcessStartInfo(Path.Combine(Sys, "netsh.exe"), a) { CreateNoWindow = true, UseShellExecute = false })) p.WaitForExit(20000); }
    static void Netsh(string a) { NetshRaw("advfirewall firewall " + a); }
    /// The name of the network connection that carries the hotspot's gateway address, for netsh.
    public static string HotspotIface() { try { foreach (var ni in NetworkInterface.GetAllNetworkInterfaces()) foreach (var ua in ni.GetIPProperties().UnicastAddresses) if (ua.Address.ToString() == "192.168.137.1") return ni.Name; } catch (Exception) { } return null; }
    public static void Off() { try { DnsRedirect.Stop(); } catch (Exception) { } Set(false); Netsh("delete rule name=\"" + Rule + "\""); Netsh("delete rule name=\"" + DnsRule + "\""); using (var k = Registry.LocalMachine.OpenSubKey(Once, true)) if (k != null) k.DeleteValue("Ghostlight", false); }
    public static int Run(int parent, string stopFile) {
        if (!new WindowsPrincipal(WindowsIdentity.GetCurrent()).IsInRole(WindowsBuiltInRole.Administrator)) return 2;
        var me = Assembly.GetExecutingAssembly().Location; Process p; try { p = Process.GetProcessById(parent); } catch (ArgumentException) { return 3; }
        try {
            using (var k = Registry.LocalMachine.CreateSubKey(Once)) k.SetValue("Ghostlight", "\"" + me + "\" --restore");            // if the power fails now, the next start of Windows cleans up
            Netsh("delete rule name=\"" + Rule + "\""); Netsh("add rule name=\"" + Rule + "\" dir=in action=allow protocol=TCP localport=80 localip=192.168.137.1 remoteip=192.168.137.0/24 profile=any program=\"" + me + "\"");
            Netsh("delete rule name=\"" + DnsRule + "\""); Netsh("add rule name=\"" + DnsRule + "\" dir=in action=allow protocol=UDP localport=53 remoteip=192.168.137.0/24 profile=any program=\"" + me + "\"");
            Set(true);
            try { DnsRedirect.Start(IPAddress.Parse("192.168.137.1"), UpdateServer.Host, HotspotIface()); } catch (Exception) { }     // the Ghost ignores the hotspot's DNS, so answer its hardcoded resolver instead
            while (!p.HasExited && !File.Exists(stopFile)) Thread.Sleep(250);
        } finally { Off(); } return 0;
    }
}

// The stock Ghost sends its name lookups to a hardcoded public resolver (OpenDNS) and ignores the DNS the hotspot
// hands out, so the hosts-file redirect never reaches it; Windows Internet Connection Sharing also forwards those
// lookups straight out to the real resolver before any local server could answer. This intercepts the Ghost's
// forwarded DNS on the router path with WinDivert: it answers the update host itself (pointing it at this PC) and
// lets every other name through, so the Ghost still believes it is online. The elevated helper sets it up and tears
// it down, alongside the firewall rule. WinDivert's two files are carried inside the app and unpacked to run.
public static class DnsRedirect {
    const string Filter = "udp.DstPort == 53 and (ip.DstAddr == 208.67.222.222 or ip.DstAddr == 208.67.220.220)";   // the Ghost's hardcoded OpenDNS
    const uint LayerNetwork = 0, LayerForward = 1; const byte Outbound = 0x02;
    static readonly IntPtr Invalid = new IntPtr(-1);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern IntPtr LoadLibrary(string path);
    [DllImport("WinDivert64.dll", CharSet = CharSet.Ansi, SetLastError = true)] static extern IntPtr WinDivertOpen(string filter, uint layer, short priority, ulong flags);
    [DllImport("WinDivert64.dll", SetLastError = true)] static extern bool WinDivertRecv(IntPtr h, byte[] packet, uint len, out uint recvLen, ref Addr addr);
    [DllImport("WinDivert64.dll", SetLastError = true)] static extern bool WinDivertSend(IntPtr h, byte[] packet, uint len, out uint sendLen, ref Addr addr);
    [DllImport("WinDivert64.dll", SetLastError = true)] static extern bool WinDivertClose(IntPtr h);
    [DllImport("WinDivert64.dll", SetLastError = true)] static extern bool WinDivertHelperCalcChecksums(byte[] packet, uint len, ref Addr addr, ulong flags);
    [StructLayout(LayoutKind.Sequential)] struct Addr { public long Timestamp; public byte Layer, Event, Flags, Reserved1; public uint Reserved2, IfIdx, SubIfIdx; public ulong u1, u2, u3, u4, u5; }

    static IntPtr capture = Invalid, inject = Invalid; static volatile bool stop; static Thread worker; static string tempDir;
    public static void Start(IPAddress gateway, string host, string ifname) {
        stop = false; if (!Load()) return;
        capture = WinDivertOpen(Filter, LayerForward, 0, 0); if (capture == Invalid) return;              // forwarded (routed) hotspot traffic
        inject = WinDivertOpen("false", LayerNetwork, 0, 0); if (inject == Invalid) { WinDivertClose(capture); capture = Invalid; return; }   // just to inject the reply
        var gw = gateway.GetAddressBytes(); worker = new Thread(() => Loop(gw, host)) { IsBackground = true }; worker.Start();
    }
    static bool Load() {
        try {
            tempDir = Path.Combine(Path.GetTempPath(), "ghostlight-wd-" + Guid.NewGuid().ToString("N")); Directory.CreateDirectory(tempDir);
            foreach (var n in new[] { "WinDivert64.dll", "WinDivert64.sys" }) File.WriteAllBytes(Path.Combine(tempDir, n), Resource(n));
            return LoadLibrary(Path.Combine(tempDir, "WinDivert64.dll")) != IntPtr.Zero;
        } catch (Exception) { return false; }
    }
    static byte[] Resource(string n) { using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream(n)) { var b = new byte[s.Length]; for (int i = 0; i < b.Length;) i += s.Read(b, i, b.Length - i); return b; } }
    static void Loop(byte[] gw, string host) {
        var buf = new byte[65535];
        while (!stop) {
            var a = new Addr(); uint got;
            if (!WinDivertRecv(capture, buf, (uint)buf.Length, out got, ref a)) { if (stop) break; continue; }
            try {
                int ihl = (buf[0] & 0x0F) * 4, dns = ihl + 8;                                            // IPv4 header, then the 8-byte UDP header
                var q = new byte[got - dns]; Array.Copy(buf, dns, q, 0, q.Length);
                var name = Name(q); var src = buf[12] + "." + buf[13] + "." + buf[14] + "." + buf[15];
                if (name != null && name.Equals(host, StringComparison.OrdinalIgnoreCase) && src.StartsWith("192.168.137.")) {
                    var p = Packet(buf, ihl, Answer(q, gw)); var b = a; b.Layer = (byte)LayerNetwork; b.Flags = Outbound;     // answer the Ghost directly as a locally sent packet
                    uint n2; WinDivertHelperCalcChecksums(p, (uint)p.Length, ref b, 0); WinDivertSend(inject, p, (uint)p.Length, out n2, ref b);   // the original query is dropped, so the real resolver never replies
                } else { uint n2; WinDivertSend(capture, buf, got, out n2, ref a); }                      // forward every other lookup to the real resolver
            } catch (Exception) { try { uint n2; WinDivertSend(capture, buf, got, out n2, ref a); } catch (Exception) { } }
        }
    }
    /// An IPv4+UDP reply from the resolver back to the Ghost: the addresses swapped, source port 53, checksums left for WinDivert.
    static byte[] Packet(byte[] query, int ihl, byte[] dns) {
        var p = new byte[20 + 8 + dns.Length]; p[0] = 0x45; p[8] = 64; p[9] = 17; Put16(p, 2, (ushort)p.Length);
        Array.Copy(query, 16, p, 12, 4); Array.Copy(query, 12, p, 16, 4);                                // src = resolver (old dst), dst = Ghost (old src)
        Put16(p, 20, 53); Array.Copy(query, ihl, p, 22, 2); Put16(p, 24, (ushort)(8 + dns.Length)); Array.Copy(dns, 0, p, 28, dns.Length);
        return p;
    }
    static void Put16(byte[] b, int at, ushort v) { b[at] = (byte)(v >> 8); b[at + 1] = (byte)v; }
    static string Name(byte[] q) {
        if (q.Length < 13) return null; int o = 12; var parts = new List<string>();
        while (o < q.Length) { int l = q[o]; if (l == 0) break; if ((l & 0xC0) != 0 || o + 1 + l > q.Length) return null; parts.Add(Encoding.ASCII.GetString(q, o + 1, l)); o += 1 + l; }
        return string.Join(".", parts);
    }
    static byte[] Answer(byte[] q, byte[] gw) {
        int o = 12; while (o < q.Length && q[o] != 0) o += 1 + q[o]; int qend = o + 5;                   // name + terminator + qtype + qclass
        var r = new List<byte> { q[0], q[1], 0x81, 0x80, 0, 1, 0, 1, 0, 0, 0, 0 };                       // id, flags (response), QD=1 AN=1
        for (int i = 12; i < qend && i < q.Length; i++) r.Add(q[i]);                                      // echo the question
        r.AddRange(new byte[] { 0xC0, 0x0C, 0, 1, 0, 1, 0, 0, 0, 30, 0, 4 }); r.AddRange(gw);            // A record, TTL 30, pointing at the PC
        return r.ToArray();
    }
    public static void Stop() {
        stop = true;
        if (capture != Invalid) { WinDivertClose(capture); capture = Invalid; } if (inject != Invalid) { WinDivertClose(inject); inject = Invalid; }
        if (worker != null) { try { worker.Join(1500); } catch (Exception) { } worker = null; }
        if (tempDir != null) { try { Directory.Delete(tempDir, true); } catch (Exception) { } tempDir = null; }
    }
}
