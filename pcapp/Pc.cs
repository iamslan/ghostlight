// What the app changes on the PC, and how it puts everything back.
using System; using System.Collections.Generic; using System.Diagnostics; using System.IO; using System.IO.Pipes; using System.Linq; using System.Net; using System.Net.NetworkInformation; using System.Net.Sockets; using System.Reflection; using System.Runtime.InteropServices; using System.Security.Cryptography; using System.Runtime.CompilerServices; using System.Security.Principal; using System.Text; using System.Text.RegularExpressions; using System.Threading; using System.Threading.Tasks;
using Microsoft.Win32; using Windows.Foundation; using Windows.Networking.Connectivity; using Windows.Networking.NetworkOperators;

static class Await {      // so that building needs no Windows SDK
    public static async Task<T> AsTask<T>(this IAsyncOperation<T> o) { while (o.Status == AsyncStatus.Started) await Task.Delay(50); return o.GetResults(); }
    public static async Task AsTask(this IAsyncAction o) { while (o.Status == AsyncStatus.Started) await Task.Delay(50); o.GetResults(); }
}
public interface IPc { string HomeWifi(); Msg Problem(); Task HotspotOn(string name, string password); string[] Guests(); Task<bool> Keep(); string State(); void Describe(); Task HotspotOff(); Task RedirectOn(); Task RedirectOff(); IPAddress Address { get; } int WebPort { get; } }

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
    // --- what the log needs to explain a failed installation: kinds and numbers, never a name or a whole address
    [MethodImpl(MethodImplOptions.NoInlining)] static string Security(NetworkOperatorTetheringAccessPointConfiguration c) { return c.AuthenticationKind.ToString(); }
    [MethodImpl(MethodImplOptions.NoInlining)] static int SecurityNumber(NetworkOperatorTetheringAccessPointConfiguration c) { return (int)c.AuthenticationKind; }
    [MethodImpl(MethodImplOptions.NoInlining)] static void SetSecurity(NetworkOperatorTetheringAccessPointConfiguration c, int kind) { c.AuthenticationKind = (TetheringWiFiAuthenticationKind)kind; }
    /// Older Windows has no such setting, and throws as soon as the method that names it is called.
    static string Ask(Func<object> f) { try { return Convert.ToString(f()); } catch (Exception e) { return "unknown (" + e.GetType().Name + ")"; } }
    public string State() { return Ask(() => { var m = Manager(); var c = m.GetCurrentAccessPointConfiguration(); return m.TetheringOperationalState + ", " + Ask(() => c.Band) + ", " + Ask(() => Security(c)) + ", address " + (UpdateServer.CanUse(Address) ? "ready" : "missing"); }); }
    public void Describe() {
        foreach (var n in NetworkInterface.GetAllNetworkInterfaces().Where(n => n.NetworkInterfaceType != NetworkInterfaceType.Loopback && (n.OperationalStatus == OperationalStatus.Up || n.NetworkInterfaceType == NetworkInterfaceType.Wireless80211)))
            Log.Write("Network: " + n.Description + ", " + n.NetworkInterfaceType + ", " + n.OperationalStatus);
        Log.Write("Online over: " + Ask(() => { var p = NetworkInformation.GetInternetConnectionProfile(); return p == null ? "nothing" : p.IsWlanConnectionProfile ? "Wi-Fi" : "cable or other"; }) + ", hotspot: " + Ask(() => NetworkOperatorTetheringManager.GetTetheringCapabilityFromConnectionProfile(NetworkInformation.GetInternetConnectionProfile())) + ", now " + State());
        Log.Write("Channel of this PC's Wi-Fi: " + Ask(() => { var m = Regex.Match(Output("netsh.exe", "wlan show interfaces"), @"(?im)^\s*(?:Channel|Canal|Kanal)\s*:\s*(\d+)"); return m.Success ? m.Groups[1].Value : "unknown"; }));
        Log.Write("Security programs: " + Ask(() => { using (var q = new System.Management.ManagementObjectSearcher(@"root\SecurityCenter2", "SELECT displayName FROM AntiVirusProduct")) using (var all = q.Get()) return string.Join(", ", all.Cast<System.Management.ManagementBaseObject>().Select(x => Convert.ToString(x["displayName"])).Distinct()); }));
    }
    static string Output(string exe, string a) { using (var p = Process.Start(new ProcessStartInfo(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.System), exe), a) { CreateNoWindow = true, UseShellExecute = false, RedirectStandardOutput = true })) { var t = p.StandardOutput.ReadToEndAsync(); if (!p.WaitForExit(8000)) { p.Kill(); return ""; } return t.Result; } }
    /// Who is on the hotspot: "phone" for an address that was made up, as phones do, and "device" for a built-in one, as the Ghost has.
    public static string Kind(string mac) { var h = Regex.Replace(mac ?? "", "[^0-9a-fA-F]", ""); return h.Length != 12 ? "unknown" : (Convert.ToInt32(h.Substring(0, 2), 16) & 2) != 0 ? "phone" : "device"; }
    static string Maker(string mac) { var h = Regex.Replace(mac ?? "", "[^0-9a-fA-F]", ""); return h.Length == 12 && Kind(mac) == "device" ? " " + h.Substring(0, 6) : ""; }
    string last = "";
    public string[] Guests() {
        string[] who; string text;
        try { var all = Manager().GetTetheringClients().Select(c => c.MacAddress).ToArray(); who = all.Select(Kind).ToArray(); text = string.Join(", ", all.Select(m => Kind(m) + Maker(m))); }
        catch (Exception) { try { who = Enumerable.Repeat("unknown", (int)Manager().ClientCount).ToArray(); } catch (Exception) { who = new string[0]; } text = string.Join(", ", who); }
        if (text != last) { last = text; Log.Write("On the hotspot: " + (text == "" ? "nobody" : text)); } return who;
    }
    bool starting;
    /// Windows closes a hotspot that nobody uses, or when the PC's own network changes. True: it was closed, and is open again.
    public async Task<bool> Keep() {
        if (starting) return false; starting = true;
        try {
            var m = Manager(); if (m.TetheringOperationalState != TetheringOperationalState.Off) return false;
            Log.Write("Windows closed the hotspot. Opening it again.");
            var r = await m.StartTetheringAsync().AsTask();
            Log.Write("Opened again: " + r.Status + " " + r.AdditionalErrorMessage); return r.Status == TetheringOperationStatus.Success;
        } catch (Exception e) { var t = e.GetType().Name + " " + e.HResult.ToString("x8"); if (t != trouble) Log.Write("The hotspot does not answer: " + (trouble = t)); return false; } finally { starting = false; }
    }
    string trouble;
    public async Task HotspotOn(string name, string password) {
        var m = Manager(); var c = m.GetCurrentAccessPointConfiguration();
        if (!File.Exists(Saved)) {
            Directory.CreateDirectory(Dir); bool wait = true; try { wait = NetworkOperatorTetheringManager.IsNoConnectionsTimeoutEnabled(); } catch (Exception) { }
            var t = string.Join("\n", c.Ssid, c.Passphrase, (int)c.Band, wait, m.TetheringOperationalState == TetheringOperationalState.On, Ask(() => SecurityNumber(c)));
            File.WriteAllBytes(Saved, ProtectedData.Protect(Encoding.UTF8.GetBytes(t), null, DataProtectionScope.CurrentUser));
        }
        if (m.TetheringOperationalState != TetheringOperationalState.Off) await m.StopTetheringAsync().AsTask();
        c.Ssid = name; c.Passphrase = password; c.Band = TetheringWiFiBand.TwoPointFourGigahertz;                          // the Ghost has no 5 GHz
        Log.Write("Hotspot before: " + Ask(() => c.Band) + ", " + Ask(() => Security(c)) + "; can do 2.4 GHz: " + Ask(() => c.IsBandSupported(TetheringWiFiBand.TwoPointFourGigahertz)));
        try { SetSecurity(c, 0); } catch (Exception e) { Log.Write("This Windows cannot choose the security of a hotspot: " + e.GetType().Name); }      // 0 = WPA2. The Ghost knows no WPA3, and Windows may have been set to it
        await m.ConfigureAccessPointAsync(c).AsTask();
        try { await NetworkOperatorTetheringManager.DisableNoConnectionsTimeoutAsync().AsTask(); } catch (Exception e) { Log.Write("An unused hotspot may close by itself: " + e.GetType().Name); }
        var r = await m.StartTetheringAsync().AsTask();
        Log.Write("Hotspot start: " + r.Status + " " + r.AdditionalErrorMessage);
        if (r.Status != TetheringOperationStatus.Success) throw new Friendly(Lang.F("Windows could not open the hotspot ({0}). Switch the PC's Wi-Fi off and on, then try again.", r.Status));
        // Windows shows the address, takes it away again a moment later, and needs some seconds before it can be used: wait until it stays
        var end = DateTime.UtcNow.AddSeconds(45); DateTime? since = null;
        while (DateTime.UtcNow < end) { if (!UpdateServer.CanUse(Address)) since = null; else if (since == null) since = DateTime.UtcNow; else if (DateTime.UtcNow - since > TimeSpan.FromSeconds(3)) break; await Task.Delay(200); }
        Log.Write("Hotspot now: " + State()); if (since != null && DateTime.UtcNow < end) return;
        throw new Friendly("The hotspot opened, but not with its usual address. Restart the PC and try again.");
    }
    public static bool HotspotLeft { get { return File.Exists(Saved); } }
    public async Task HotspotOff() {
        if (!File.Exists(Saved)) return;
        var o = Encoding.UTF8.GetString(ProtectedData.Unprotect(File.ReadAllBytes(Saved), null, DataProtectionScope.CurrentUser)).Split('\n'); var m = Manager(); var c = m.GetCurrentAccessPointConfiguration();
        if (m.TetheringOperationalState != TetheringOperationalState.Off) await m.StopTetheringAsync().AsTask();
        c.Ssid = o[0]; c.Passphrase = o[1]; c.Band = (TetheringWiFiBand)int.Parse(o[2]); int kind; if (o.Length > 5 && int.TryParse(o[5], out kind)) try { SetSecurity(c, kind); } catch (Exception) { } await m.ConfigureAccessPointAsync(c).AsTask();
        if (bool.Parse(o[3])) try { await NetworkOperatorTetheringManager.EnableNoConnectionsTimeoutAsync().AsTask(); } catch (Exception) { }
        if (bool.Parse(o[4])) await m.StartTetheringAsync().AsTask(); File.Delete(Saved);
    }

    // The old update address must lead to this PC. That needs administrator rights, so a second, invisible copy of the app
    // does it. That copy watches this one: whatever happens to this window, it puts the PC back and leaves.
    Process helper; string stopFile;
    public async Task RedirectOn() {
        if (helper != null) await RedirectOff();                                                     // a second try starts from nothing
        var name = "ghostlight-" + Guid.NewGuid().ToString("N"); stopFile = Path.Combine(Path.GetTempPath(), name + ".stop"); var said = new TaskCompletionSource<string>(); bool met = false;
        var ear = new NamedPipeServerStream(name, PipeDirection.In, 1, PipeTransmissionMode.Byte, PipeOptions.Asynchronous);                 // the helper tells here what it does
        var hear = Task.Run(() => {
            try { ear.WaitForConnection(); met = true; using (var r = new StreamReader(ear, Encoding.UTF8)) for (string l; (l = r.ReadLine()) != null;) if (l.StartsWith("log ")) Log.Write("Helper: " + l.Substring(4)); else said.TrySetResult(l); }
            catch (Exception) { }
        });
        try { helper = Process.Start(new ProcessStartInfo(Assembly.GetExecutingAssembly().Location, "--helper " + Process.GetCurrentProcess().Id + " \"" + stopFile + "\"") { Verb = "runas", UseShellExecute = true, WindowStyle = ProcessWindowStyle.Hidden }); }
        catch (System.ComponentModel.Win32Exception e) { ear.Dispose(); Log.Write("Helper not started: error " + e.NativeErrorCode); throw new Friendly("Windows needs your permission for this step. Try again and choose Yes."); }
        for (int i = 0; i < 120 && !said.Task.IsCompleted; i++) { if (!met && i > 20 && Helper.Redirected()) { Log.Write("The helper works, but does not talk."); return; } if (helper.HasExited) { await Task.WhenAny(said.Task, Task.Delay(1000)); break; } await Task.Delay(500); }
        var end = said.Task.IsCompleted ? said.Task.Result : ""; if (end == "ready") return;
        if (!met) ear.Dispose();
        Log.Write("The helper is not ready: " + (end != "" ? end : helper.HasExited ? "it closed with " + Ask(() => helper.ExitCode) : "no answer"));
        if (end.StartsWith("stuck ")) throw new Friendly(Lang.F("Windows did not let this app answer your Ghost (error {0}). A security program may block it. Pause it for a few minutes and try again. If that does not help, choose *Report a problem* at the bottom left.", end.Substring(6)));
        throw new Friendly("The helper of this app closed before it was ready. A security program may have stopped it. Pause it for a few minutes and try again.");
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
    public static bool Redirected() { try { using (var f = new FileStream(Hosts, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete)) using (var r = new StreamReader(f)) return r.ReadToEnd().Contains(Mark); } catch (IOException) { return false; } catch (UnauthorizedAccessException) { return false; } }
    public static string Edit(string text, bool on) {
        var keep = text.Split('\n').Where(x => !x.TrimEnd('\r').EndsWith(Mark)).ToArray(); var t = string.Join("\n", keep);
        return on ? (t.Length == 0 || t.EndsWith("\n") ? t : t + "\r\n") + "192.168.137.1\t" + UpdateServer.Host + "\t" + Mark + "\r\n" : t;
    }
    static void Set(bool on) { Write(Hosts, on); DnsFlushResolverCache(); }
    /// Some people and programs protect this file as read-only: that is lifted for the moment of writing, and put back.
    public static void Write(string file, bool on) {
        var enc = Encoding.GetEncoding(28591); bool locked = false;
        try {
            for (int i = 0; ; i++) try { var old = File.Exists(file) ? File.ReadAllText(file, enc) : ""; var t = Edit(old, on); if (t != old) File.WriteAllText(file, t, enc); return; }
                catch (IOException) { if (i == 20) throw; Thread.Sleep(250); }
                catch (UnauthorizedAccessException) { if (locked || !File.Exists(file) || (File.GetAttributes(file) & FileAttributes.ReadOnly) == 0) throw; File.SetAttributes(file, File.GetAttributes(file) & ~FileAttributes.ReadOnly); locked = true; }
        } finally { if (locked) try { File.SetAttributes(file, File.GetAttributes(file) | FileAttributes.ReadOnly); } catch (Exception) { } }
    }
    public static int NetshRaw(string a) { using (var p = Process.Start(new ProcessStartInfo(Path.Combine(Sys, "netsh.exe"), a) { CreateNoWindow = true, UseShellExecute = false })) return p.WaitForExit(20000) ? p.ExitCode : -1; }
    static int Netsh(string a) { return NetshRaw("advfirewall firewall " + a); }
    /// The name of the network connection that carries the hotspot's gateway address, for netsh.
    public static string HotspotIface() { try { foreach (var ni in NetworkInterface.GetAllNetworkInterfaces()) foreach (var ua in ni.GetIPProperties().UnicastAddresses) if (ua.Address.ToString() == "192.168.137.1") return ni.Name; } catch (Exception) { } return null; }
    public static void Off() {
        var bad = new List<Exception>(); foreach (var a in new Action[] { DnsRedirect.Stop, () => Set(false), () => Netsh("delete rule name=\"" + Rule + "\""), () => Netsh("delete rule name=\"" + DnsRule + "\""), () => { using (var k = Registry.LocalMachine.OpenSubKey(Once, true)) if (k != null) k.DeleteValue("Ghostlight", false); } }) try { a(); } catch (Exception e) { bad.Add(e); Tell("log Putting back: " + Why(e)); }
        if (bad.Count > 0) throw bad[0];                                 // every step was tried
    }
    static StreamWriter voice;
    /// One line for the log of the window that started this helper.
    public static void Tell(string s) { var v = voice; if (v != null) lock (v) try { v.WriteLine(s.Replace("\r", " ").Replace("\n", " ")); } catch (Exception) { } }
    public static string Why(Exception e) { return e.GetType().Name + " " + e.HResult.ToString("x8") + " " + e.Message; }
    static bool Step(string what, Action a) { try { a(); Tell("log " + what + ": done"); return true; } catch (Exception e) { Tell("log " + what + ": " + Why(e)); return false; } }
    public static int Run(int parent, string stopFile) {
        try { var c = new NamedPipeClientStream(".", Path.GetFileNameWithoutExtension(stopFile), PipeDirection.Out); c.Connect(5000); voice = new StreamWriter(c, new UTF8Encoding(false)) { AutoFlush = true }; } catch (Exception) { }
        bool admin = new WindowsPrincipal(WindowsIdentity.GetCurrent()).IsInRole(WindowsBuiltInRole.Administrator);
        Tell("log Started, administrator: " + admin); if (!admin) return 2;
        var me = Assembly.GetExecutingAssembly().Location; Process p; try { p = Process.GetProcessById(parent); } catch (ArgumentException) { return 3; }
        try {
            Step("Clean-up after a power cut", () => { using (var k = Registry.LocalMachine.CreateSubKey(Once)) k.SetValue("Ghostlight", "\"" + me + "\" --restore"); });            // if the power fails now, the next start of Windows cleans up
            Step("Firewall", () => {
                Netsh("delete rule name=\"" + Rule + "\""); var a = Netsh("add rule name=\"" + Rule + "\" dir=in action=allow protocol=TCP localport=80 localip=192.168.137.1 remoteip=192.168.137.0/24 profile=any program=\"" + me + "\"");
                Netsh("delete rule name=\"" + DnsRule + "\""); var b = Netsh("add rule name=\"" + DnsRule + "\" dir=in action=allow protocol=UDP localport=53 remoteip=192.168.137.0/24 profile=any program=\"" + me + "\"");
                if (a != 0 || b != 0) throw new IOException("netsh " + a + " " + b); });
            Step("Hosts file", () => { Tell("log Hosts file is: " + (File.Exists(Hosts) ? File.GetAttributes(Hosts).ToString() : "missing")); Set(true); });                // only a second way: the Ghost does not ask Windows for names
            string bad; try { bad = DnsRedirect.Start(IPAddress.Parse("192.168.137.1"), UpdateServer.Host, HotspotIface()); } catch (Exception e) { Tell("log Driver: " + Why(e)); bad = (e.HResult & 0xFFFF).ToString(); }     // the Ghost ignores the hotspot's DNS, so answer its hardcoded resolver instead
            if (bad != null) { Tell("stuck " + bad); return 4; }                                     // without this the Ghost never finds its update: say so now, not after ten minutes of waiting
            Tell("log Driver: done"); Tell("ready"); string before = "";
            for (int i = 0; !p.HasExited && !File.Exists(stopFile); i++) { Thread.Sleep(250); var now = DnsRedirect.Seen; if (i % 8 == 0 && now != before) Tell("log " + (before = now)); }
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

    static IntPtr capture = Invalid, inject = Invalid; static volatile bool stop; static Thread worker; static string tempDir; static int asked, others, failed;
    /// What came from the hotspot to the resolver that the Ghost uses.
    public static string Seen { get { return asked + others + failed == 0 ? "" : "Names asked on the hotspot: update server " + asked + ", others " + others + ", answers not sent " + failed; } }
    /// null when it works, otherwise the number of Windows' error
    public static string Start(IPAddress gateway, string host, string ifname) {
        stop = false; asked = others = failed = 0; var bad = Load(); if (bad != null) return bad;
        capture = WinDivertOpen(Filter, LayerForward, 0, 0); if (capture == Invalid) { var n = Marshal.GetLastWin32Error(); Helper.Tell("log Driver, forwarding: error " + n); return n.ToString(); }              // forwarded (routed) hotspot traffic
        inject = WinDivertOpen("false", LayerNetwork, 0, 0); if (inject == Invalid) { var n = Marshal.GetLastWin32Error(); Helper.Tell("log Driver, answering: error " + n); WinDivertClose(capture); capture = Invalid; return n.ToString(); }   // just to inject the reply
        var gw = gateway.GetAddressBytes(); worker = new Thread(() => Loop(gw, host)) { IsBackground = true }; worker.Start(); return null;
    }
    static string Load() {
        tempDir = Path.Combine(Path.GetTempPath(), "ghostlight-wd-" + Guid.NewGuid().ToString("N")); Directory.CreateDirectory(tempDir);
        foreach (var n in new[] { "WinDivert64.dll", "WinDivert64.sys" }) File.WriteAllBytes(Path.Combine(tempDir, n), Resource(n));
        if (LoadLibrary(Path.Combine(tempDir, "WinDivert64.dll")) != IntPtr.Zero) return null;
        var bad = Marshal.GetLastWin32Error(); Helper.Tell("log Driver, library: error " + bad); return bad.ToString();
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
                    uint n2; WinDivertHelperCalcChecksums(p, (uint)p.Length, ref b, 0); if (WinDivertSend(inject, p, (uint)p.Length, out n2, ref b)) asked++; else failed++;   // the original query is dropped, so the real resolver never replies
                } else { uint n2; others++; WinDivertSend(capture, buf, got, out n2, ref a); }                      // forward every other lookup to the real resolver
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
