// Lets test/run.py call the app's engine from outside.
using System; using System.IO; using System.Linq; using System.Net; using System.Text; using System.Threading; using System.Threading.Tasks;
static class Test {
    static int Main(string[] a) {
        Console.OutputEncoding = Console.InputEncoding = new UTF8Encoding(false); Func<string, string> t = x => Encoding.UTF8.GetString(Bytes.Hex(x));
        try {
            switch (a[0]) {
                case "package": File.WriteAllBytes(a[1], Package.Build(File.ReadAllBytes(a[2]), t(a[3]), t(a[4]), Bytes.Hex(a[5]))); break;
                case "lzma": File.WriteAllBytes(a[2], Lzma.Pack(File.ReadAllBytes(a[1]))); break;
                case "serve": using (var s = new UpdateServer(IPAddress.Loopback, int.Parse(a[1]), File.ReadAllBytes(a[2]))) { Console.WriteLine("ready"); bool ok = s.Done.Task.Wait(40000); Console.WriteLine(ok && s.Asked.Task.IsCompleted && s.Sent == s.Size ? "all sent" : "timeout"); Thread.Sleep(500); } break;
                case "send": using (var g = new GhostLink("127.0.0.1", int.Parse(a[1]))) { int last = 0; Console.WriteLine(g.Send(Bytes.Hex(a[2]), File.ReadAllBytes(a[3]), p => last = p) ? "sent " + last : "wrong key"); } break;
                case "wifi": using (var g = new GhostLink("127.0.0.1", int.Parse(a[1]))) Console.WriteLine(g.NewWifi(Bytes.Hex(a[2]), t(a[3]), t(a[4])) ? "done" : "wrong key"); break;
                case "newkey": using (var g = new GhostLink("127.0.0.1", int.Parse(a[1]))) { byte[] kept = null; var nk = g.NewKey(x => kept = x); Console.WriteLine(nk == null ? "none" : Bytes.Hex(nk) + (nk == kept ? "" : " not kept")); } break;
                case "setup": Console.WriteLine(GhostLink.SetupPassword(Bytes.Hex(a[1]))); break;
                case "file": bool risky; var m = GhostLink.FileProblem(File.ReadAllBytes(a[1]), File.ReadAllBytes(a[2]), out risky); Console.WriteLine(m == null ? "fine" : risky ? "risky" : "no"); break;
                case "hosts": Console.Write(Convert.ToBase64String(Encoding.GetEncoding(28591).GetBytes(Helper.Edit(Encoding.GetEncoding(28591).GetString(Convert.FromBase64String(a[2])), a[1] == "on")))); break;
                case "hostsfile": Helper.Write(a[1], a[2] == "on"); Console.WriteLine("written, read-only: " + ((File.GetAttributes(a[1]) & FileAttributes.ReadOnly) != 0)); break;
                case "kind": Console.WriteLine(string.Join(" ", a.Skip(1).Select(RealPc.Kind))); break;
                case "reopen": using (var s = new UpdateServer(IPAddress.Loopback, int.Parse(a[1]), new byte[] { 1, 2, 3 })) { s.Reopen().Wait(); s.Reopen().Wait(); Console.WriteLine("ready"); Console.WriteLine(s.Done.Task.Wait(15000) ? "all sent" : "timeout"); } break;
                case "describe": Log.Open("log.txt", a[1]); new RealPc().Describe(); Console.Write(File.ReadAllText(Path.Combine(a[1], "log.txt"))); break;      // only looks
                case "helper": var ear = new System.IO.Pipes.NamedPipeServerStream(Path.GetFileNameWithoutExtension(a[1]), System.IO.Pipes.PipeDirection.In); var run = Task.Run(() => Helper.Run(System.Diagnostics.Process.GetCurrentProcess().Id, a[1])); ear.WaitForConnection(); Console.WriteLine(new StreamReader(ear).ReadLine()); Console.WriteLine(run.Result); break;      // without rights it must only say so
                case "hotspot": Log.Open("log.txt", a[1]); var real = new RealPc(); real.HotspotOn("GHOSTLIGHT-TEST", Bytes.EasyPassword(10)).Wait(); Console.WriteLine("on: " + real.State()); real.HotspotOff().Wait(); Console.WriteLine("off: " + real.State()); break;      // by hand only: opens a real hotspot for some seconds
                case "keys": var k = new Keys(a[1]); for (int i = 1; i < 4; i++) k.Remember(Enumerable.Repeat((byte)i, 16).ToArray(), i == 2 ? null : "10.0.0." + i); k.Remember(Enumerable.Repeat((byte)2, 16).ToArray(), "10.0.0.9"); k.Forget(Enumerable.Repeat((byte)1, 16).ToArray()); int n = new Keys(a[1] + "2").Import(a[2]); Console.WriteLine(string.Join(" ", k.All().Select(g => g.Key[0] + "@" + g.Ip)) + " import " + n); break;
                case "find": Finder.Port = int.Parse(a[1]); var f = Finder.Look(TimeSpan.FromSeconds(5), CancellationToken.None, only: new[] { "127.0.0.9", "127.0.0.1" }).Result; Console.WriteLine(f == null ? "nobody" : f.Version); break;
                case "pc": var pc = new RealPc(); Console.WriteLine("problem: " + (pc.Problem() ?? "none") + "; network name read: " + (pc.HomeWifi() != "") + "; redirected: " + Helper.Redirected()); break;      // only looks
                default: return 9;
            } return 0;
        } catch (Exception e) { Console.WriteLine("ERROR " + e.GetBaseException().Message); return 1; }
    }
}
