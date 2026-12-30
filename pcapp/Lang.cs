// The languages. English is written in the code itself and is the name under which lang/texts.txt lists the translations.
using System; using System.Collections.Generic; using System.Globalization; using System.Linq;
public static class Lang {
    public static readonly List<string> Codes = new List<string> { "en" }; public static readonly HashSet<string> Missing = new HashSet<string>(); public static string Now = "en";
    static readonly Dictionary<string, Dictionary<string, string>> all = new Dictionary<string, Dictionary<string, string>>();
    public static void Load(string texts) {
        Dictionary<string, string> t = null; foreach (var l in texts.Replace("\r", "").Split('\n')) {
            if (l.StartsWith("= ")) all[l.Substring(2).Replace("\\n", "\n")] = t = new Dictionary<string, string>(); else if (l.Length > 3 && l[0] != '#' && t != null) t[l.Substring(0, 2)] = l.Substring(3).Replace("\\n", "\n");
        }
        Codes.AddRange(all["English"].Keys.Where(c => !Codes.Contains(c)));
    }
    public static string Name(string code) { return code == "en" ? "English" : all["English"][code]; }
    /// the language of Windows, if we speak it
    public static string Usual() { var c = CultureInfo.CurrentUICulture.TwoLetterISOLanguageName; return Codes.Contains(c) ? c : "en"; }
    public static string T(string s) { Dictionary<string, string> t; string r; if (Now == "en" || s.Length == 0) return s; if (all.TryGetValue(s, out t) && t.TryGetValue(Now, out r)) return r; Missing.Add(s); return s; }
    public static Msg F(string s, params object[] a) { return new Msg(s, a); }
}
/// A text that can be shown in any language, also after it was made. Any string becomes one by itself.
public sealed class Msg {
    public readonly string Key; readonly object[] with; public Msg(string key, params object[] a) { Key = key; with = a; }
    public static implicit operator Msg(string s) { return s == null ? null : new Msg(s); }
    public override string ToString() { return with.Length == 0 ? Lang.T(Key) : string.Format(Lang.T(Key), with); }
}
