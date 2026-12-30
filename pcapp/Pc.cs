// What the app changes on the PC, and how it puts everything back.
using System; using System.Diagnostics; using System.IO; using System.Linq; using System.Net; using System.Net.NetworkInformation; using System.Reflection; using System.Runtime.InteropServices; using System.Security.Cryptography; using System.Security.Principal; using System.Text; using System.Threading; using System.Threading.Tasks;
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
        for (int i = 0; i < 40; i++) { if (NetworkInterface.GetAllNetworkInterfaces().SelectMany(n => n.GetIPProperties().UnicastAddresses).Any(a => a.Address.Equals(Address))) return; await Task.Delay(500); }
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
    const string Mark = "# ghostlight-app", Rule = "Ghostlight app", Once = @"SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce"; static readonly string Sys = Environment.GetFolderPath(Environment.SpecialFolder.System);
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
    static void Netsh(string a) { using (var p = Process.Start(new ProcessStartInfo(Path.Combine(Sys, "netsh.exe"), "advfirewall firewall " + a) { CreateNoWindow = true, UseShellExecute = false })) p.WaitForExit(20000); }
    public static void Off() { Set(false); Netsh("delete rule name=\"" + Rule + "\""); using (var k = Registry.LocalMachine.OpenSubKey(Once, true)) if (k != null) k.DeleteValue("Ghostlight", false); }
    public static int Run(int parent, string stopFile) {
        if (!new WindowsPrincipal(WindowsIdentity.GetCurrent()).IsInRole(WindowsBuiltInRole.Administrator)) return 2;
        var me = Assembly.GetExecutingAssembly().Location; Process p; try { p = Process.GetProcessById(parent); } catch (ArgumentException) { return 3; }
        try {
            using (var k = Registry.LocalMachine.CreateSubKey(Once)) k.SetValue("Ghostlight", "\"" + me + "\" --restore");            // if the power fails now, the next start of Windows cleans up
            Netsh("delete rule name=\"" + Rule + "\""); Netsh("add rule name=\"" + Rule + "\" dir=in action=allow protocol=TCP localport=80 localip=192.168.137.1 remoteip=192.168.137.0/24 profile=any program=\"" + me + "\"");
            Set(true); while (!p.HasExited && !File.Exists(stopFile)) Thread.Sleep(250);
        } finally { Off(); } return 0;
    }
}
