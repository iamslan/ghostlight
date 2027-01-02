// The log of the installer and of the window, and the report file for GitHub. Nothing private goes in; see apps/journal.py,
// which does the same for the program in the background.
using System; using System.Collections.Generic; using System.Diagnostics; using System.IO; using System.Linq; using System.Text; using System.Text.RegularExpressions;
public static class Log {
    static string file; static readonly object door = new object(); static readonly Dictionary<string, int> seen = new Dictionary<string, int>();
    public const string Issues = "https://github.com/iamslan/ghostlight/issues/new";
    public static string Folder { get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Ghostlight"); } }
    public static void Open(string name, string folder = null) { file = Path.Combine(folder ?? Folder, name); try { Directory.CreateDirectory(Path.GetDirectoryName(file)); if (File.Exists(file) && new FileInfo(file).Length > 1000000) { File.Delete(file + ".old"); File.Move(file, file + ".old"); } } catch (IOException) { } catch (UnauthorizedAccessException) { } }
    public static void Write(string s) { if (file == null) return; lock (door) try { File.AppendAllText(file, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + "  " + Clean(s) + "\r\n"); } catch (IOException) { } catch (UnauthorizedAccessException) { } }
    public static void Write(string what, Exception e) { while (e is AggregateException && e.InnerException != null) e = e.InnerException; var f = e as Friendly2; Write(what + ": " + (f != null ? f.Plain : e.GetType().Name + ": " + e.Message + "\r\n" + e.StackTrace)); }
    public static string Clean(string s) {
        s = Regex.Replace(s, @"(?i)\b(code|token|key|secret|password|state)=[^\s&""']+", "$1=[hidden]"); s = Regex.Replace(s, @"[\w.+-]+@[\w-]+\.[\w.-]+", "[e-mail]"); s = Regex.Replace(s, @"(?i)([a-z]:[\\/]+users[\\/]+)[^\\/""'\r\n]+", "$1[me]");
        foreach (var x in new[] { Environment.UserName, Environment.MachineName }) if (x.Length >= 3) s = Regex.Replace(s, @"(?<!\w)" + Regex.Escape(x) + @"(?!\w)", "[me]", RegexOptions.IgnoreCase);
        s = Regex.Replace(s, @"(?i)\b[0-9a-f]{2}(?:[:-][0-9a-f]{2}){5}\b", "[device]");
        return Regex.Replace(s, @"(?<![\d.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\d.])", m => { if (m.Value.StartsWith("127.") || m.Value == "0.0.0.0" || m.Value == "192.168.137.1") return m.Value; int n; if (!seen.TryGetValue(m.Value, out n)) seen[m.Value] = n = seen.Count + 1; return "[address " + n + "]"; });
    }
    static string Tail(string name) { try { using (var f = new FileStream(Path.Combine(Folder, name), FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete)) using (var r = new StreamReader(f, Encoding.UTF8)) { var l = r.ReadToEnd().Split('\n'); return Clean(string.Join("\n", l.Skip(Math.Max(0, l.Length - 1500)))).Replace("```", "'''").Trim(); } } catch (IOException) { return "(none)"; } catch (UnauthorizedAccessException) { return "(none)"; } }
    /// Writes the report into Downloads, shows it in Explorer, and returns where it is.
    public static string Report(IEnumerable<string> facts) {
        var home = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile); var dir = new[] { Path.Combine(home, "Downloads"), Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), home }.First(Directory.Exists);
        var to = Path.Combine(dir, "Ghostlight report " + DateTime.Now.ToString("yyyy-MM-dd HH.mm.ss") + ".txt"); var t = new StringBuilder("# Ghostlight report\n\n**What did you do, and what happened instead?**\n\n(write it here)\n\n");
        t.Append("- Windows: " + Microsoft.Win32.Registry.GetValue(@"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows NT\CurrentVersion", "ProductName", "?") + ", build " + Microsoft.Win32.Registry.GetValue(@"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows NT\CurrentVersion", "CurrentBuildNumber", "?") + "\n"); foreach (var f in facts) t.Append("- " + Clean(f) + "\n");
        foreach (var n in new[] { new[] { "Installer", "install-log.txt" }, new[] { "Program", "log.txt" }, new[] { "Window", "window-log.txt" } }) t.Append("\n## " + n[0] + "\n\n```\n" + Tail(n[1]) + "\n```\n");
        File.WriteAllText(to, t.ToString(), new UTF8Encoding(false)); Process.Start("explorer.exe", "/select,\"" + to + "\""); return to;
    }
}
/// An error whose English text is known, so that a log never holds a name or an address that was put into it.
public interface Friendly2 { string Plain { get; } }
