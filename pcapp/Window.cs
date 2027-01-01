// GhostlightWindow.exe: the face of the PC program. An icon next to the clock, a small panel for the volume and a quick
// sentence, and a window that shows the control page. The work itself is done by GhostlightCompanion.exe, which starts this
// program and which it talks to on this PC only.
using System; using System.Collections.Generic; using System.Diagnostics; using System.IO; using System.Linq; using System.Net; using System.Runtime.InteropServices; using System.Text; using System.Threading; using System.Threading.Tasks;
using System.Web.Script.Serialization; using System.Windows; using System.Windows.Controls; using System.Windows.Controls.Primitives; using System.Windows.Input; using System.Windows.Interop; using System.Windows.Markup; using System.Windows.Media; using System.Windows.Media.Imaging; using System.Windows.Shapes; using System.Windows.Threading;
using Microsoft.Web.WebView2.Core; using Microsoft.Web.WebView2.Wpf; using Forms = System.Windows.Forms; using Draw = System.Drawing; using Map = System.Collections.Generic.Dictionary<string, object>;

/// What the companion knows, asked over http on this PC.
sealed class Link {
    public readonly string Base; public Map State; public bool Alive, Ever; readonly JavaScriptSerializer json = new JavaScriptSerializer { MaxJsonLength = 4000000 };
    public Link(int port) { Base = "http://127.0.0.1:" + port; }
    async Task<string> Ask(string path, string body, int seconds) {
        var r = (HttpWebRequest)WebRequest.Create(Base + path); r.Proxy = null; r.KeepAlive = false;
        if (body != null) { r.Method = "POST"; r.ContentType = "application/json"; var b = Encoding.UTF8.GetBytes(body); using (var s = await r.GetRequestStreamAsync()) await s.WriteAsync(b, 0, b.Length); }
        var answer = r.GetResponseAsync(); if (await Task.WhenAny(answer, Task.Delay(seconds * 1000)) != answer) { r.Abort(); try { await answer; } catch (WebException) { } throw new WebException("timeout"); }
        using (var a = await answer) using (var t = new StreamReader(a.GetResponseStream(), Encoding.UTF8)) return await t.ReadToEndAsync();
    }
    public async Task Look() { try { State = json.Deserialize<Map>(await Ask("/api/state", null, 6)); Alive = Ever = true; } catch (Exception e) when (e is WebException || e is IOException || e is ArgumentException) { Alive = false; } }
    /// null when it worked, or what went wrong
    public async Task<string> Do(string what, object with) { return (await Get(what, with)).Item2; }
    /// the answer, and null or what went wrong
    public async Task<Tuple<Map, string>> Get(string what, object with) { Map got = null; var bad = await Try(async () => got = json.Deserialize<Map>(await Ask("/api/" + what, json.Serialize(with), what == "ask" ? 120 : 40))); return Tuple.Create(got ?? new Map(), bad); }
    async Task<string> Try(Func<Task> work) {
        try { await work(); return null; }
        catch (WebException e) { if (e.Response == null) return "Ghostlight on your PC does not answer. Is it still running?"; try { using (var t = new StreamReader(e.Response.GetResponseStream(), Encoding.UTF8)) return json.Deserialize<Map>(t.ReadToEnd())["error"].ToString(); } catch (Exception) { return "Something went wrong on your PC. Try again."; } }
    }
    static object At(Map m, params string[] path) { object o = m; foreach (var p in path) { var d = o as Map; if (d == null || !d.TryGetValue(p, out o)) return null; } return o; }
    public bool Is(params string[] path) { return At(State, path) as bool? == true; }
    public string Text(params string[] path) { return At(State, path) as string; }
    public double? Number(params string[] path) { var o = At(State, path); return o is int || o is decimal || o is double ? Convert.ToDouble(o) : (double?)null; }
    public bool Connected { get { return Alive && Is("connected"); } }
}

/// The person's language, theme and window place, kept between starts.
sealed class Memory {
    readonly string file; public Map Has = new Map();
    public Memory(string folder) { file = System.IO.Path.Combine(folder, "window.json"); try { Has = new JavaScriptSerializer().Deserialize<Map>(File.ReadAllText(file)) ?? Has; } catch (Exception) { } }
    public string Get(string k) { object o; return Has.TryGetValue(k, out o) ? o as string : null; }
    public void Set(string k, string v) { if (Get(k) == v) return; Has[k] = v; try { File.WriteAllText(file, new JavaScriptSerializer().Serialize(Has)); } catch (IOException) { } catch (UnauthorizedAccessException) { } }
}

sealed class Panel : Window {
    readonly Link link; readonly FrameworkElement root; readonly Action open; readonly DispatcherTimer settle = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(140) }; bool filling, dragging, listening, enough, guest; int turn; public DateTime ClosedAt; public bool Stay; public bool Busy { get; private set; }
    readonly Slider volume; readonly TextBlock note, percent;
    T Get<T>(string n) where T : class { return (T)(object)root.FindName(n); }
    public Panel(Link link, Action open) {
        this.link = link; this.open = open; WindowStyle = WindowStyle.None; AllowsTransparency = true; Background = Brushes.Transparent; ShowInTaskbar = false; Topmost = true; ResizeMode = ResizeMode.NoResize; SizeToContent = SizeToContent.WidthAndHeight; FontFamily = new FontFamily("Segoe UI Variable Text, Segoe UI"); FontSize = 14; Title = "Ghostlight";
        using (var s = App.Part("Panel.xaml")) root = (FrameworkElement)XamlReader.Load(s); Content = root; volume = Get<Slider>("volume"); note = Get<TextBlock>("note"); percent = Get<TextBlock>("percent");
        Deactivated += (s, e) => { if (!Stay) Away(); }; PreviewKeyDown += (s, e) => { if (e.Key == Key.Escape) Away(); };
        PreviewMouseWheel += (s, e) => { volume.Value += e.Delta > 0 ? 2 : -2; e.Handled = true; };
        volume.ValueChanged += (s, e) => { percent.Text = Math.Round(volume.Value) + " %"; if (filling) return; dragging = true; settle.Stop(); settle.Start(); };
        settle.Tick += async (s, e) => { settle.Stop(); var v = Math.Round(volume.Value) / 100; var said = Lang.T("Volume") + ": " + Math.Round(v * 100) + " %"; await Sure("volume", new { level = v }, () => Math.Abs((link.Number("player", "volume") ?? 9) - v) < .02, said); dragging = false; };
        Get<Button>("mute").Click += async (s, e) => { var on = !link.Is("player", "muted"); await Sure("mute", new { on }, () => link.Is("player", "muted") == on, Lang.T(on ? "Muted" : "Sound is back on")); };
        Get<Button>("stop").Click += async (s, e) => await Sure("stop", new { }, () => link.Number("player", "state") == 1, Lang.T("Sound stopped."));
        Get<Button>("open").Click += (s, e) => { Away(); open(); }; var words = Get<TextBox>("words"); words.TextChanged += (s, e) => Get<TextBlock>("hint").Visibility = words.Text == "" ? Visibility.Visible : Visibility.Hidden;
        Get<Button>("send").Click += (s, e) => Say(words); words.KeyDown += (s, e) => { if (e.Key == Key.Enter) Say(words); }; Get<Button>("mic").Click += (s, e) => Listen(); SizeChanged += (s, e) => Place();
    }
    async void Say(TextBox words, string tongue = null) {
        var text = words.Text.Trim(); if (text == "") { words.Focus(); return; }
        var me = ++turn; Busy = true; Tell(Lang.T("Your Ghost is thinking…"), true); var r = await link.Get("ask", new { text, lang = tongue ?? Lang.Now }); if (me != turn) return; if (r.Item2 != null) { Tell(Lang.T(r.Item2), false, true); Later(me, 8); return; }
        object o; var answer = r.Item1.TryGetValue("answer", out o) ? o as string ?? "" : ""; words.Text = ""; if (r.Item1.TryGetValue("spoken", out o) && o as bool? == false) { Tell(answer); Later(me, 6 + answer.Length / 14); return; }
        Tell(answer, true); var began = false;
        for (var i = 0; i < 240 && me == turn; i++) { await Task.Delay(400); await link.Look(); var on = link.Number("player", "state") == 4; began |= on; if (began && !on || !began && i > 12) break; }
        if (me == turn) { Tell(answer); Later(me, 4); }
    }
    /// A question by voice. The same keys or button again mean: that was all.
    public async void Listen(bool called = false) {
        if (listening) { enough = true; return; }
        if (!IsVisible) Come(called); var me = ++turn; Busy = true; var words = Get<TextBox>("words");
        if (!link.Is("ear", "have")) { Tell(Lang.T(link.Is("ear", "can") || !link.Alive ? "To hear you, your PC needs one download. Open Ghostlight and click the microphone." : "This PC cannot listen."), false, true); Later(me, 10); return; }
        listening = true; enough = false; Mark(); words.Text = ""; byte[] sound = null; string bad = null, used = ""; double most = 1; var bar = Get<ProgressBar>("busy");
        try {
            if (link.Number("player", "state") == 4) await link.Do("stop", new { });                      // not its own voice
            Tell(Lang.T("Listening… Speak now.")); bar.Visibility = Visibility.Visible; bar.Value = 0;
            var blip = link.Do("listening", new { }); sound = await Ear.Question((n, v) => { used = n; most = v; }, () => enough || me != turn, v => Dispatcher.BeginInvoke((Action)(() => { if (listening) bar.Value = Math.Max(bar.Value * .8, Math.Min(100, Math.Sqrt(v) * 260)); })));
        } catch (IOException e) { bad = e.Message; } finally { listening = false; Mark(); }
        if (me != turn) return; if (bad != null) { Tell(Lang.T(bad), false, true); Later(me, 10); return; }
        if (most < .0005 && used != "") { Tell(Lang.F("No sound comes from “{0}”. Choose another microphone in the settings of Ghostlight.", used).ToString(), false, true); Later(me, 12); return; }
        Tell(Lang.T("Understanding…"), true); var r = await link.Get("hear", new { sound = Convert.ToBase64String(sound), lang = Lang.Now }); if (me != turn) return; object o; var text = r.Item1.TryGetValue("text", out o) ? o as string ?? "" : "";
        if (text == "") { Tell(Lang.T(r.Item2 ?? "I heard nothing. Check your microphone and try again."), false, true); Later(me, 6); return; }
        words.Text = text; Say(words, Spoken(r.Item1));
    }
    /// the language somebody spoke, which is also the one to answer in
    public static string Spoken(Map m) { object o; return m.TryGetValue("lang", out o) ? o as string : null; }
    /// A whole question that came with the Ghost's name.
    public async void Ask(string text, string tongue) { if (listening) return; if (!IsVisible) Come(true); Busy = true; await link.Do("listening", new { }); Get<TextBox>("words").Text = text; Say(Get<TextBox>("words"), tongue); }
    void Mark() { var b = Get<Button>("mic"); b.SetResourceReference(Control.ForegroundProperty, listening ? "Red" : "Ink"); b.ToolTip = Lang.T(listening ? "Stop listening" : "Ask with your voice"); System.Windows.Automation.AutomationProperties.SetName(b, (string)b.ToolTip); }
    /// A panel that came by itself also leaves by itself, unless somebody is using it.
    async void Later(int me, int seconds) { Busy = false; if (!guest) return; do await Task.Delay(seconds * 1000); while (me == turn && IsMouseOver); if (me == turn && !IsActive && !Stay) Away(); }
    /// Asks for something, and says it is done only when the Ghost says so.
    async Task Sure(string what, object with, Func<bool> done, string said) {
        var me = ++turn; Tell(Lang.T("One moment…"), true); var bad = await link.Do(what, with);
        for (var i = 0; bad == null && i < 12 && me == turn; i++) { await link.Look(); if (link.Connected && done()) { if (me == turn) { Tell("✓ " + said); Show(false); } return; } await Task.Delay(300); }
        if (me == turn) { Tell(Lang.T(bad ?? "Your Ghost did not confirm this. Try again."), false, true); dragging = false; Show(false); }
    }
    void Tell(string text, bool working = false, bool wrong = false) { note.Text = text; note.SetResourceReference(TextBlock.ForegroundProperty, wrong ? "Red" : "Soft"); var b = Get<ProgressBar>("busy"); b.IsIndeterminate = working; b.Value = 0; b.Visibility = working ? Visibility.Visible : Visibility.Hidden; }
    /// Fills in what the Ghost reported last.
    public void Show(bool fresh) {
        filling = true; var on = link.Connected; Get<TextBlock>("status").Text = Lang.T(on ? "Your Ghost is connected" : "Your Ghost is not connected"); Get<Ellipse>("dot").Fill = on ? Brushes.MediumSeaGreen : Brushes.IndianRed;
        var c = link.Text("claude", "show"); var t = Get<TextBlock>("claude"); t.Text = !link.Is("claude", "on") || c == null ? "" : c == "working" && link.Text("claude", "plan", "what") != null ? Lang.F("Step {0} of {1}: {2}", link.Number("claude", "plan", "step"), link.Number("claude", "plan", "of"), link.Text("claude", "plan", "what")).ToString() : Lang.F(c == "waiting" ? "{0} is waiting for you" : c == "done" ? "{0} is done" : "{0} is working", link.Text("claude", "who") ?? "Claude").ToString(); t.Visibility = t.Text == "" ? Visibility.Collapsed : Visibility.Visible;
        if (!dragging) volume.Value = Math.Round((link.Number("player", "volume") ?? 0) * 100); percent.Text = Math.Round(volume.Value) + " %"; Get<Button>("mute").Content = link.Is("player", "muted") ? "\uE74F" : "\uE767"; Get<Button>("mute").ToolTip = Lang.T(link.Is("player", "muted") ? "Unmute" : "Mute");
        Get<Button>("mute").IsEnabled = on; Get<Button>("send").IsEnabled = Get<Button>("mic").IsEnabled = link.Alive; Get<Button>("stop").Visibility = on && (link.Number("player", "state") ?? 1) != 1 ? Visibility.Visible : Visibility.Collapsed;      // only while there is something to stop
        volume.IsEnabled = on; Get<TextBox>("words").IsEnabled = link.Alive;
        if (fresh) { Get<Button>("stop").Content = Lang.T("Stop the sound"); Get<Button>("open").Content = Lang.T("Open Ghostlight"); Get<Button>("send").Content = Lang.T("Ask"); Get<TextBlock>("hint").Text = Lang.T("Ask your Ghost"); AutomationNames(); Mark(); if (turn == 0) Tell(""); }
        filling = false;
    }
    void AutomationNames() { System.Windows.Automation.AutomationProperties.SetName(volume, Lang.T("Volume")); System.Windows.Automation.AutomationProperties.SetName(Get<TextBox>("words"), Lang.T("Ask your Ghost")); System.Windows.Automation.AutomationProperties.SetName(Get<Button>("mute"), Lang.T("Mute")); }
    /// called: by keys or by name, while somebody works or plays in another program, which then keeps the keyboard
    public void Come(bool called = false) { turn++; guest = called; Busy = false; Tell(""); Show(true); ShowActivated = !called; Show(); UpdateLayout(); Place(); if (called) { Topmost = false; Topmost = true; } else { Activate(); volume.Focus(); } }
    void Place() { var w = SystemParameters.WorkArea; Left = w.Right - ActualWidth + 2; Top = w.Bottom - ActualHeight + 2; }
    void Away() { if (!IsVisible) return; ClosedAt = DateTime.UtcNow; if (listening) turn++; Busy = false; Hide(); }
}

/// Keys that work in every program. Windows gives them to one program only, the first that asks.
sealed class Keys {
    [DllImport("user32.dll")] static extern bool RegisterHotKey(IntPtr w, int id, uint with, uint key); [DllImport("user32.dll")] static extern bool UnregisterHotKey(IntPtr w, int id);
    readonly HwndSource at = new HwndSource(new HwndSourceParameters("GhostlightKeys") { ParentWindow = new IntPtr(-3), WindowStyle = 0 }); string now = ""; public bool Taken { get; private set; }
    public Keys(Action pressed) { at.AddHook((IntPtr h, int m, IntPtr w, IntPtr l, ref bool done) => { if (m == 0x312) { done = true; pressed(); } return IntPtr.Zero; }); }
    /// "Ctrl+Alt+G", or "" for none; true when something changed
    public bool Use(string keys) {
        if (keys == now) return false; if (now != "") UnregisterHotKey(at.Handle, 1); now = keys; Taken = false; if (keys == "") return true;
        uint with = 0x4000, key = 0; foreach (var k in keys.Split('+')) { int f; if (k == "Ctrl") with |= 2; else if (k == "Alt") with |= 1; else if (k == "Shift") with |= 4; else if (k == "Space") key = 32; else if (k.Length == 1) key = k[0]; else if (k[0] == 'F' && int.TryParse(k.Substring(1), out f)) key = (uint)(111 + f); }
        Taken = key == 0 || !RegisterHotKey(at.Handle, 1, with, key); return true;
    }
}

sealed class Face : Window {
    readonly App app; readonly WebView2 web = new WebView2(); CoreWebView2Environment around; public bool Leaving; DispatcherTimer again;
    public Face(App app) {
        this.app = app; Title = "Ghostlight"; Width = 1180; Height = 820; MinWidth = 400; MinHeight = 520; WindowStartupLocation = WindowStartupLocation.CenterScreen; Content = web; SetResourceReference(BackgroundProperty, "Paper"); Icon = BitmapFrame.Create(App.Part("icon.ico"));
        var place = (app.Memory.Get("place") ?? "").Split(' ').Select(x => { double d; return double.TryParse(x, System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out d) ? d : double.NaN; }).ToArray();
        if (place.Length == 5 && !place.Any(double.IsNaN)) { Width = Math.Max(MinWidth, place[2]); Height = Math.Max(MinHeight, place[3]); if (place[0] > SystemParameters.VirtualScreenLeft - 50 && place[1] > SystemParameters.VirtualScreenTop - 20 && place[0] < SystemParameters.VirtualScreenLeft + SystemParameters.VirtualScreenWidth - 200 && place[1] < SystemParameters.VirtualScreenTop + SystemParameters.VirtualScreenHeight - 100) { WindowStartupLocation = WindowStartupLocation.Manual; Left = place[0]; Top = place[1]; } if (place[4] == 1) WindowState = WindowState.Maximized; }
        SourceInitialized += (s, e) => app.Bar(this); Closing += (s, e) => { Keep(); if (Leaving) return; e.Cancel = true; Hide(); app.FirstHide(); }; Loaded += async (s, e) => await Begin();
        IsVisibleChanged += (s, e) => { if (web.CoreWebView2 == null) return; if (IsVisible) web.CoreWebView2.Resume(); else Sleep(); };
    }
    async void Sleep() { await Task.Delay(500); try { if (!IsVisible) await web.CoreWebView2.TrySuspendAsync(); } catch (InvalidOperationException) { } catch (COMException) { } }
    void Keep() { var r = RestoreBounds; if (!r.IsEmpty) app.Memory.Set("place", string.Format(System.Globalization.CultureInfo.InvariantCulture, "{0:0} {1:0} {2:0} {3:0} {4}", r.Left, r.Top, r.Width, r.Height, WindowState == WindowState.Maximized ? 1 : 0)); }
    async Task Begin() {
        try { around = await CoreWebView2Environment.CreateAsync(null, System.IO.Path.Combine(app.Folder, "window")); await web.EnsureCoreWebView2Async(around); }
        catch (Exception e) when (e is WebView2RuntimeNotFoundException || e is COMException || e is DllNotFoundException || e is UnauthorizedAccessException) { app.NoFace(); return; }
        var c = web.CoreWebView2; c.Settings.IsStatusBarEnabled = false; c.Settings.AreDevToolsEnabled = false; c.Settings.AreBrowserAcceleratorKeysEnabled = false; c.Settings.AreDefaultScriptDialogsEnabled = false; c.Settings.IsPasswordAutosaveEnabled = false; c.Settings.IsGeneralAutofillEnabled = false;
        c.NewWindowRequested += (s, e) => { e.Handled = true; Outside(e.Uri); };
        c.PermissionRequested += (s, e) => { e.State = Ours(e.Uri) && e.IsUserInitiated && e.PermissionKind == CoreWebView2PermissionKind.Microphone ? CoreWebView2PermissionState.Allow : CoreWebView2PermissionState.Deny; };      // the microphone button on our own page, and nothing else
        c.NavigationStarting += (s, e) => { if (!Ours(e.Uri)) { e.Cancel = true; Outside(e.Uri); } };
        c.NavigationCompleted += (s, e) => { if (e.IsSuccess) return; if (again == null) { again = new DispatcherTimer { Interval = TimeSpan.FromSeconds(1.5) }; again.Tick += (x, y) => { again.Stop(); c.Navigate(app.Page); }; } again.Start(); };
        c.ScriptDialogOpening += (s, e) => { var hold = e.GetDeferral(); Dispatcher.BeginInvoke((Action)(() => { if (e.Kind == CoreWebView2ScriptDialogKind.Alert) { MessageBox.Show(this, e.Message, "Ghostlight"); e.Accept(); } else if (MessageBox.Show(this, e.Message, "Ghostlight", MessageBoxButton.OKCancel) == MessageBoxResult.OK) e.Accept(); hold.Complete(); })); };
        c.WebMessageReceived += (s, e) => { if (Ours(e.Source)) Heard(e.WebMessageAsJson); }; c.Navigate(app.Page);
    }
    bool Ours(string uri) { Uri u; return Uri.TryCreate(uri, UriKind.Absolute, out u) && u.Scheme == "http" && u.IsLoopback && u.Port == app.Port; }
    static void Outside(string uri) { Uri u; if (Uri.TryCreate(uri, UriKind.Absolute, out u) && u.Scheme == "https") Process.Start(new ProcessStartInfo(u.AbsoluteUri) { UseShellExecute = true }); }
    void Heard(string message) {
        Map m; try { m = new JavaScriptSerializer().Deserialize<Map>(message); } catch (ArgumentException) { return; } object o; if (m == null) return;
        if (m.TryGetValue("lang", out o) && o is string && Lang.Codes.Contains((string)o)) { app.Memory.Set("lang", (string)o); app.Speak((string)o); }
        if (m.TryGetValue("dark", out o) && o is bool) { app.Memory.Set("dark", (bool)o ? "1" : "0"); app.Paint((bool)o); }
        Uri u; if (m.TryGetValue("signin", out o) && Uri.TryCreate(o as string, UriKind.Absolute, out u) && u.Scheme == "https" && u.Host == "www.bungie.net") SignIn(u);
    }
    /// Bungie's own page in its own window. It ends by sending us to https://localhost/, which nobody has to copy any more.
    async void SignIn(Uri start) {
        var view = new WebView2(); var w = new Window { Title = start.Host, Owner = this, Width = 560, Height = 780, WindowStartupLocation = WindowStartupLocation.CenterOwner, Content = view, Icon = Icon }; w.SourceInitialized += (s, e) => app.Bar(w); w.Closed += (s, e) => view.Dispose(); w.Show();
        try { await view.EnsureCoreWebView2Async(around); } catch (Exception) { w.Close(); return; }
        var c = view.CoreWebView2; c.Settings.AreDevToolsEnabled = false; c.Settings.IsPasswordAutosaveEnabled = false; c.SourceChanged += (s, e) => { Uri u; if (Uri.TryCreate(c.Source, UriKind.Absolute, out u)) w.Title = u.Host; };      // the title always says whose page it is
        c.NavigationStarting += async (s, e) => { if (!Back(e.Uri)) return; e.Cancel = true; w.Close(); var bad = await app.Link.Do("signin", new { address = e.Uri }); Tell(bad == null ? "signed-in" : "!" + bad); }; c.Navigate(start.AbsoluteUri);
    }
    public static bool Back(string uri) { Uri u; return Uri.TryCreate(uri, UriKind.Absolute, out u) && u.Scheme == "https" && u.Host == "localhost" && u.Query.Contains("code="); }
    void Tell(string s) { if (web.CoreWebView2 != null) web.CoreWebView2.PostWebMessageAsString(s); }
    public void Come() { Show(); if (WindowState == WindowState.Minimized) WindowState = WindowState.Normal; Activate(); Topmost = true; Topmost = false; }
}

sealed class App : Application {
    public int Port = 8750; public Link Link; public Memory Memory; public string Folder; public string Page { get { return "http://localhost:" + Port + "/"; } } readonly Forms.NotifyIcon icon = new Forms.NotifyIcon(); Panel panel; Face face; string look = ""; bool dark, noFace; Keys keys;
    public static Stream Part(string n) { return typeof(App).Assembly.GetManifestResourceStream(n); }
    [DllImport("user32.dll")] static extern bool AllowSetForegroundWindow(int pid); [DllImport("user32.dll")] static extern bool DestroyIcon(IntPtr h); [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr h, int what, ref int v, int size);
    [STAThread] static int Main(string[] a) {
        var i = Array.IndexOf(a, "--port"); int port; if (i < 0 || i + 1 >= a.Length || !int.TryParse(a[i + 1], out port)) port = 8750; bool first, small = a.Contains("--panel"), quiet = small || a.Contains("--hidden");
        using (var one = new Mutex(true, "GhostlightWindow" + port, out first)) using (var show = new EventWaitHandle(false, EventResetMode.AutoReset, "GhostlightShow" + port)) {
            if (!first) {
                if (!quiet) { AllowSetForegroundWindow(-1); show.Set(); }
                try { if (!one.WaitOne(2500)) return 0; } catch (AbandonedMutexException) { }                              // it was just closing, so this one takes over
            }
            var app = new App { Port = port, ShutdownMode = ShutdownMode.OnExplicitShutdown }; app.Folder = System.IO.Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Ghostlight"); var f = Array.IndexOf(a, "--folder"); if (f >= 0 && f + 1 < a.Length) app.Folder = a[f + 1]; var w = Array.IndexOf(a, "--mic"); if (w >= 0 && w + 1 < a.Length) Mic.Pretend = System.IO.Path.GetFullPath(a[w + 1]); Directory.CreateDirectory(app.Folder); Environment.CurrentDirectory = app.Folder;
            Log.Open("window-log.txt", app.Folder); Log.Write("---- Window starts, port " + port + (quiet ? ", hidden" : "")); AppDomain.CurrentDomain.UnhandledException += (s, e) => Log.Write("Crash", (Exception)e.ExceptionObject);
            ThreadPool.RegisterWaitForSingleObject(show, (o, t) => app.Dispatcher.BeginInvoke((Action)app.Open), null, -1, false); app.Startup += (s, e) => { app.Begin(quiet); app.Follow(a); if (small) app.Small(); }; app.Run(); GC.KeepAlive(one);
        }
        return 0;
    }
    void Begin(bool quiet) {
        using (var t = new StreamReader(Part("texts.txt"), Encoding.UTF8)) Lang.Load(t.ReadToEnd()); Memory = new Memory(Folder); Link = new Link(Port); var l = Memory.Get("lang"); Lang.Now = l != null && Lang.Codes.Contains(l) ? l : Lang.Usual();
        var d = Memory.Get("dark"); Paint(d != null ? d == "1" : (Microsoft.Win32.Registry.GetValue(@"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", "AppsUseLightTheme", 1) as int?) == 0);
        panel = new Panel(Link, Open); icon.MouseUp += (s, e) => { if (e.Button == Forms.MouseButtons.Left && !panel.IsVisible && DateTime.UtcNow - panel.ClosedAt > TimeSpan.FromMilliseconds(300)) { panel.Come(); Refresh(); } }; icon.MouseDoubleClick += (s, e) => { if (e.Button == Forms.MouseButtons.Left) Open(); }; icon.BalloonTipClicked += (s, e) => Open();
        keys = new Keys(() => panel.Listen(true)); Speak(Lang.Now); Mark(); icon.Visible = true; Exit += (s, e) => { icon.Visible = false; icon.Dispose(); }; Watch(); if (!quiet) Open();
    }
    /// for tests: the panel by itself, which then stays open
    async void Small() { panel.Stay = true; await Link.Look(); panel.Come(); }
    async void Refresh() { await Link.Look(); Mark(); if (panel.IsVisible) panel.Show(false); }
    /// Closes together with the companion that started it, so that an update never finds these files in use.
    void Follow(string[] a) {
        var i = Array.IndexOf(a, "--parent"); int id; if (i < 0 || i + 1 >= a.Length || !int.TryParse(a[i + 1], out id)) return;
        try { var p = Process.GetProcessById(id); p.EnableRaisingEvents = true; p.Exited += (s, e) => Dispatcher.BeginInvoke((Action)Leave); if (p.HasExited) Leave(); } catch (ArgumentException) { Leave(); } catch (System.ComponentModel.Win32Exception) { }
    }
    bool left;
    /// Asks the companion for news for as long as it answers.
    async void Watch() {
        for (var gone = 0; gone < (Link.Ever ? 3 : 20); gone = Link.Alive ? 0 : gone + 1) { await Link.Look(); Mark(); Hearing(); if (panel.IsVisible) panel.Show(false); await Task.Delay(!Link.Alive ? 700 : panel.IsVisible ? 900 : 2500); }
        Leave();
    }
    /// Follows the two settings of the page: the keys, and whether to wait for the Ghost's name.
    void Hearing() {
        if (!Link.Alive) return; if (keys.Use(Link.Text("talk", "key") ?? "")) { var _ = Link.Do("talk", new { taken = keys.Taken }); }
        Mic.Chosen = Link.Text("talk", "mic") ?? ""; var all = Mic.All(); var now = Link.Number("on_pc", "pid") + "\n" + string.Join("\n", all); if (now != mics) { mics = now; var _ = Link.Do("talk", new { mics = all }); }
        if (!Waits || waiting) return; Wait();
    }
    string mics = ""; bool waiting; DateTime deaf; bool Waits { get { return !left && Link.Alive && Link.Is("talk", "always") && Link.Is("ear", "have"); } }
    async void Wait() {
        if (DateTime.UtcNow < deaf) return; waiting = true; var wrong = false; var mic = Mic.Chosen;
        try {
            await Ear.Always(() => !Waits || mic != Mic.Chosen, () => panel.Busy || Link.Number("player", "state") == 4, async sound => {
                var r = await Link.Get("hear", new { sound = Convert.ToBase64String(sound), lang = Lang.Now, call = true }); object o; if (!Waits || !r.Item1.TryGetValue("called", out o) || o as bool? != true) return;
                var text = r.Item1.TryGetValue("text", out o) ? o as string ?? "" : ""; await Dispatcher.BeginInvoke((Action)(() => { if (panel.Busy) return; if (text == "") panel.Listen(true); else panel.Ask(text, Panel.Spoken(r.Item1)); }));
            });
        } catch (IOException e) { wrong = true; Log.Write("Cannot wait for the name: " + e.Message); } finally { waiting = false; }
        if (wrong) deaf = DateTime.UtcNow.AddSeconds(60);                       // the microphone may come back
    }
    void Leave() { if (left) return; left = true; keys.Use(""); Log.Write("Window ends"); if (face != null) { face.Leaving = true; face.Close(); } Shutdown(); }
    public void Open() {
        if (!noFace && face == null) try { Make(); } catch (Exception e) when (e is IOException || e is BadImageFormatException) { noFace = true; Log.Write("No window, using the browser", e); }              // a file of the web component is missing
        if (noFace) Process.Start(new ProcessStartInfo(Page) { UseShellExecute = true }); else face.Come();
    }
    [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)] void Make() { face = new Face(this); }
    /// Without Windows' web component, the browser shows the page instead.
    public void NoFace() { noFace = true; Log.Write("No window: the web component is missing, using the browser"); if (face != null) { face.Leaving = true; face.Close(); face = null; } Open(); }
    public void FirstHide() { if (Memory.Get("told") == "1") return; Memory.Set("told", "1"); icon.ShowBalloonTip(8000, "Ghostlight", Lang.T("Ghostlight keeps running here, next to the clock. Click the icon for the volume and a quick message."), Forms.ToolTipIcon.None); }
    public void Speak(string lang) {
        Lang.Now = lang; var m = new Forms.ContextMenuStrip(); m.Items.Add(new Forms.ToolStripMenuItem(Lang.T("Open Ghostlight"), null, (s, e) => Open()) { Font = new Draw.Font(m.Font, Draw.FontStyle.Bold) }); m.Items.Add(Lang.T("Stop the sound"), null, async (s, e) => await Link.Do("stop", new { }));
        var start = new Forms.ToolStripMenuItem(Lang.T("Start with Windows")); start.Click += async (s, e) => { await Link.Do("autostart", new { on = !start.Checked }); await Link.Look(); }; m.Opening += (s, e) => start.Checked = Link.Is("on_pc", "autostart"); m.Items.Add(start); m.Items.Add(new Forms.ToolStripSeparator());
        var check = new Forms.ToolStripMenuItem(Lang.T("Check for updates")); check.Click += async (s, e) => {
            check.Enabled = false; try { await Link.Do("update", new { what = "check" }); await Link.Look(); } catch (Exception) { } check.Enabled = true;
            if (Link.Is("update", "app", "have") || Link.Is("update", "ghost", "have")) Open();      // the page shows what is new and updates in one click
            else icon.ShowBalloonTip(5000, "Ghostlight", Lang.T("You have the latest Ghostlight."), Forms.ToolTipIcon.None);
        };
        var ver = new Forms.ToolStripMenuItem("Ghostlight") { Enabled = false };
        m.Opening += (s, e) => { var v = Link.Text("app_version"); ver.Text = v != null ? "Ghostlight " + v : "Ghostlight"; check.Text = Link.Is("update", "app", "have") || Link.Is("update", "ghost", "have") ? Lang.T("Update available — open Ghostlight") : Lang.T("Check for updates"); };
        m.Items.Add(check); m.Items.Add(ver); m.Items.Add(new Forms.ToolStripSeparator());
        m.Items.Add(Lang.T("Quit Ghostlight"), null, async (s, e) => { if (MessageBox.Show(Lang.T("Quit Ghostlight? Your Ghost stops answering and calling you until you start it again."), "Ghostlight", MessageBoxButton.OKCancel) != MessageBoxResult.OK) return; await Link.Do("quit", new { }); Leave(); });
        var old = icon.ContextMenuStrip; icon.ContextMenuStrip = m; if (old != null) old.Dispose(); look = ""; Mark();
    }
    /// The icon: our speaker with its blue eye. The eye goes out while the Ghost is away, and turns red while an assistant waits for you.
    void Mark() {
        var waiting = Link.Alive && Link.Is("claude", "on") && Link.Text("claude", "show") == "waiting"; var now = Link.Connected + " " + waiting + Waits + Lang.Now; if (now == look) return; look = now;
        var tip = Lang.T(waiting ? "Your assistant is waiting for you" : Link.Connected && Waits ? "Your Ghost waits for its name" : Link.Connected ? "Your Ghost is connected" : "Your Ghost is not connected"); icon.Text = tip.Length > 60 ? tip.Substring(0, 60) : tip;
        var day = (Microsoft.Win32.Registry.GetValue(@"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", "SystemUsesLightTheme", 1) as int?) != 0; var n = Math.Max(16, Forms.SystemInformation.SmallIconSize.Width);
        using (var s = Part(day ? "tray-day.png" : "tray-night.png")) using (var b = new Draw.Bitmap(s)) using (var to = new Draw.Bitmap(n, n)) using (var g = Draw.Graphics.FromImage(to)) {
            g.SmoothingMode = Draw.Drawing2D.SmoothingMode.AntiAlias; g.InterpolationMode = Draw.Drawing2D.InterpolationMode.HighQualityBicubic; g.PixelOffsetMode = Draw.Drawing2D.PixelOffsetMode.HighQuality; g.DrawImage(b, new Draw.Rectangle(0, 0, n, n));
            var eye = Draw.ColorTranslator.FromHtml(waiting ? "#FF3B30" : day ? "#2F62FF" : "#5C9DFF"); float x = n * .4356f, r = n * .1525f; if (waiting || Link.Connected) using (var f = new Draw.SolidBrush(eye)) g.FillEllipse(f, x - r, n * .5f - r, 2 * r, 2 * r);
            var h = to.GetHicon(); var made = (Draw.Icon)Draw.Icon.FromHandle(h).Clone(); DestroyIcon(h); var old = icon.Icon; icon.Icon = made; if (old != null) old.Dispose();
        }
    }
    public void Paint(bool night) {
        dark = night; Action<string, string, string> c = (n, day, dusk) => { var b = (SolidColorBrush)new BrushConverter().ConvertFromString(night ? dusk : day); b.Freeze(); Resources[n] = b; };
        c("Paper", "#FBFCFD", "#17191D"); c("Card", "#FFFFFF", "#23262C"); c("Ink", "#26282C", "#ECEEF2"); c("Soft", "#5C636E", "#A3ABB8"); c("Line", "#C9CED6", "#454B57"); c("Pale", "#EEF1FE", "#252C45"); c("Red", "#C4242A", "#FF8585"); c("Wave", "#4A67F0", "#4A67F0"); c("Lamp", "#4A67F0", "#DCE6FF"); if (face != null) Bar(face);
    }
    public void Bar(Window w) { var h = new WindowInteropHelper(w).Handle; if (h == IntPtr.Zero) return; var on = dark ? 1 : 0; DwmSetWindowAttribute(h, 20, ref on, 4); }
}
