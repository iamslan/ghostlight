// The windows of the Ghostlight app. Each task is a plain sequence of pages: see Install, Upload and Rescue.
using System; using System.Collections.Generic; using System.IO; using System.Linq; using System.Net; using System.Net.Sockets; using System.Reflection; using System.Text; using System.Threading; using System.Threading.Tasks;
using System.Windows; using System.Windows.Controls; using System.Windows.Controls.Primitives; using System.Windows.Documents; using System.Windows.Input; using System.Windows.Media; using System.Windows.Media.Animation; using System.Windows.Media.Effects; using System.Windows.Media.Imaging; using System.Windows.Threading;
using Page = System.Windows.UIElement;

public class App : Window {
    static readonly Brush Ink = B("#26282C"), Soft = B("#5C636E"), Line = B("#C9CED6"), Wave = B("#4A67F0"), Paper = B("#FBFCFD"), Red = B("#C4242A"), Pale = B("#EEF1FE");
    static readonly FontFamily Head = new FontFamily("Bahnschrift, Segoe UI"), Text = new FontFamily("Segoe UI Variable Text, Segoe UI"), Mono = new FontFamily("Cascadia Mono, Consolas");
    static Brush B(string c) { var b = (SolidColorBrush)new BrushConverter().ConvertFromString(c); b.Freeze(); return b; }
    static byte[] Asset(string n) { using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream(n)) { var b = new byte[s.Length]; for (int i = 0; i < b.Length;) i += s.Read(b, i, b.Length - i); return b; } }
    static readonly string Version = Encoding.ASCII.GetString(Asset("version.txt")).Trim();

    readonly IPc pc; readonly Demo demo; readonly string shots; readonly Keys keys; readonly Border stage = new Border { Background = Paper }; readonly Image[] lamps = new Image[3];
    UpdateServer server; bool busyWithGhost, closing, changed; CancellationTokenSource stop = new CancellationTokenSource(); int shot;

    [STAThread] public static int Main(string[] a) {
        if (a.Length == 3 && a[0] == "--helper") return Helper.Run(int.Parse(a[1]), a[2]);
        if (a.Length == 1 && a[0] == "--restore") { try { Helper.Off(); } catch (Exception) { return 1; } return 0; }
        bool first; using (new Mutex(true, "Local\\GhostlightApp" + string.Concat(a.Take(1)).Replace("\\", ""), out first)) {
            if (!first) { MessageBox.Show("Ghostlight is already open.", "Ghostlight"); return 0; }
            var app = new Application(); var w = new App(a.Contains("--demo"), a.Length == 3 && a[1] == "--shots" ? a[2] : null);
            app.DispatcherUnhandledException += (s, e) => { e.Handled = true; if (w.shots != null) { File.WriteAllText(Path.Combine(w.shots, "error.txt"), e.Exception.ToString()); Environment.Exit(1); } MessageBox.Show("Something unexpected happened: " + e.Exception.Message + "\n\nIf the Ghost is updating, leave it plugged in.", "Ghostlight"); };
            return app.Run(w);
        }
    }
    App(bool pretend, string shotsDir) {
        shots = shotsDir; demo = pretend ? new Demo() : null; pc = pretend ? (IPc)demo : new RealPc();
        keys = new Keys(pretend ? Path.Combine(Path.GetTempPath(), "ghostlight-demo-" + Guid.NewGuid().ToString("N"), "ghosts.txt") : Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "Ghostlight", "ghosts.txt"));
        Title = pretend ? "Ghostlight (demonstration: no real Ghost, nothing is changed)" : "Ghostlight"; Width = 1040; Height = 720; MinWidth = 860; MinHeight = 600; Background = Paper; Foreground = Ink; FontFamily = Text; FontSize = 16; WindowStartupLocation = WindowStartupLocation.CenterScreen; UseLayoutRounding = true;
        Icon = Picture("icon.png");
        var g = new Grid(); g.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(0.72, GridUnitType.Star) }); g.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
        var shell = new Grid { Background = new LinearGradientBrush(Color.FromRgb(0xF7, 0xF8, 0xFA), Color.FromRgb(0xD3, 0xD8, 0xE0), 90) };
        shell.Children.Add(new Image { Source = Picture("word.png"), Height = 20, HorizontalAlignment = HorizontalAlignment.Left, VerticalAlignment = VerticalAlignment.Top, Margin = new Thickness(32, 32, 0, 0) });
        var view = new Grid(); view.Children.Add(new Image { Source = Picture("ghost.png") }); for (int i = 0; i < 3; i++) view.Children.Add(lamps[i] = new Image { Source = Picture("lamp" + i + ".png"), Opacity = 0 });
        shell.Children.Add(new Viewbox { Child = view, MaxWidth = 460, Margin = new Thickness(24, 56, 24, 24) }); g.Children.Add(shell); Grid.SetColumn(stage, 1); g.Children.Add(stage); Content = g;
        Resources.Add(typeof(TextBox), Field(typeof(TextBox))); Resources.Add(typeof(PasswordBox), Field(typeof(PasswordBox)));
        Loaded += async (s, e) => { await Main(); }; Closing += OnClose;
    }
    static BitmapImage Picture(string n) { var i = new BitmapImage(); i.BeginInit(); i.CacheOption = BitmapCacheOption.OnLoad; i.StreamSource = new MemoryStream(Asset(n)); i.EndInit(); i.Freeze(); return i; }
    static Style Field(Type t) { var s = new Style(t); foreach (var p in new[] { new Setter(Control.PaddingProperty, new Thickness(10, 9, 10, 9)), new Setter(Control.BorderBrushProperty, Line), new Setter(Control.BackgroundProperty, Brushes.White), new Setter(Control.FontSizeProperty, 17.0), new Setter(FrameworkElement.MarginProperty, new Thickness(0, 5, 0, 16)) }) s.Setters.Add(p); return s; }

    // --- the Ghost on the left: outer lights, eye, red dot
    void Lights(double outer, double eye, double red, bool breathe = false) {
        var v = new[] { outer, eye, red };
        for (int i = 0; i < 3; i++) lamps[i].BeginAnimation(OpacityProperty, breathe && v[i] > 0 && SystemParameters.ClientAreaAnimation && shots == null ? new DoubleAnimation(0.15, v[i], TimeSpan.FromSeconds(1.3)) { AutoReverse = true, RepeatBehavior = RepeatBehavior.Forever, EasingFunction = new SineEase { EasingMode = EasingMode.EaseInOut } } : new DoubleAnimation(v[i], TimeSpan.FromSeconds(shots == null ? .3 : 0)));
    }

    // --- building blocks of a page
    static TextBlock P(string t, Brush c = null, double size = 16) { var b = new TextBlock { TextWrapping = TextWrapping.Wrap, Foreground = c ?? Ink, FontSize = size, LineHeight = size * 1.45, Margin = new Thickness(0, 0, 0, 14) }; var bold = false; foreach (var x in t.Split('*')) { b.Inlines.Add(new Run(x) { FontWeight = bold ? FontWeights.SemiBold : FontWeights.Normal }); bold = !bold; } return b; }
    static Page Label(string t, Control target) { return new Label { Content = t, Target = target, Padding = new Thickness(0), FontWeight = FontWeights.SemiBold, Foreground = Ink }; }
    static Page Numbered(int n, Page c) { var g = new DockPanel { Margin = new Thickness(0, 0, 0, 2) }; var t = new TextBlock { Text = n.ToString(), FontFamily = Head, FontSize = 22, Foreground = Wave, Width = 30, Margin = new Thickness(0, -3, 0, 0) }; DockPanel.SetDock(t, Dock.Left); g.Children.Add(t); g.Children.Add(c); return g; }
    static Button Push(string t, bool main) {
        var b = new Button { Content = t, Foreground = main ? Brushes.White : Ink, Background = main ? Wave : Brushes.Transparent, BorderBrush = main ? Wave : Line, BorderThickness = new Thickness(1), FontWeight = main ? FontWeights.SemiBold : FontWeights.Normal, FontSize = 16, Padding = new Thickness(20, 10, 20, 11), Margin = new Thickness(0, 0, 10, 0), Cursor = Cursors.Hand, IsDefault = main };
        var edge = new FrameworkElementFactory(typeof(Border), "edge"); foreach (var p in new[] { new[] { Border.BackgroundProperty, Control.BackgroundProperty }, new[] { Border.BorderBrushProperty, Control.BorderBrushProperty }, new[] { Border.BorderThicknessProperty, Control.BorderThicknessProperty }, new[] { Border.PaddingProperty, Control.PaddingProperty } }) edge.SetBinding(p[0], new System.Windows.Data.Binding { Path = new PropertyPath(p[1]), RelativeSource = System.Windows.Data.RelativeSource.TemplatedParent });
        edge.SetValue(Border.CornerRadiusProperty, new CornerRadius(3)); var c = new FrameworkElementFactory(typeof(ContentPresenter)); c.SetValue(HorizontalAlignmentProperty, HorizontalAlignment.Center); edge.AppendChild(c); var tpl = new ControlTemplate(typeof(Button)) { VisualTree = edge };
        tpl.Triggers.Add(new Trigger { Property = IsMouseOverProperty, Value = true, Setters = { new Setter(Border.BackgroundProperty, main ? B("#3A55D8") : Brushes.White, "edge") } }); tpl.Triggers.Add(new Trigger { Property = IsEnabledProperty, Value = false, Setters = { new Setter(OpacityProperty, 0.45) } }); b.Template = tpl; return b;
    }
    /// Shows a page and waits for a button. The first button is the main one. 'until' ends the page by itself (answer: "").
    async Task<string> Show(string step, string title, IEnumerable<Page> body, string[] buttons, Task until = null, Action<Button> main = null, string id = null) {
        var done = new TaskCompletionSource<string>(); var dock = new DockPanel { Margin = new Thickness(48, 40, 40, 32), LastChildFill = true }; var row = new WrapPanel { Margin = new Thickness(0, 18, 0, 0) }; Button first = null;
        foreach (var t in buttons) { var b = Push(t.TrimStart('-'), first == null && !t.StartsWith("-")); if (first == null) first = b; b.Click += (s, e) => done.TrySetResult(t.TrimStart('-')); row.Children.Add(b); }
        DockPanel.SetDock(row, Dock.Bottom); if (buttons.Length > 0) dock.Children.Add(row);
        var st = new StackPanel { MaxWidth = 560, HorizontalAlignment = HorizontalAlignment.Left }; if (step != null) st.Children.Add(P(step, Soft, 14)); st.Children.Add(new TextBlock { Text = title, FontFamily = Head, FontWeight = FontWeights.SemiBold, FontSize = 32, LineHeight = 37, TextWrapping = TextWrapping.Wrap, Margin = new Thickness(0, step == null ? 0 : -10, 0, 18) }); foreach (var x in body) st.Children.Add(x);
        dock.Children.Add(new ScrollViewer { Content = st, VerticalScrollBarVisibility = ScrollBarVisibility.Auto, Focusable = false }); stage.Child = dock; if (main != null) main(first);
        if (until != null) { var u = until.ContinueWith(t => done.TrySetResult("")); }
        if (stop.IsCancellationRequested) throw new OperationCanceledException(); using (stop.Token.Register(() => done.TrySetCanceled())) {
            if (shots != null) { await Task.Delay(700); Snap(id ?? title); if ((until == null || title.StartsWith("Wake")) && buttons.Length > 0) return demo.Press(title, buttons); }
            return await done.Task;
        }
    }
    void Snap(string name) { UpdateLayout(); var el = (FrameworkElement)Content; var r = new RenderTargetBitmap((int)(el.ActualWidth * 1.5), (int)(el.ActualHeight * 1.5), 144, 144, PixelFormats.Pbgra32); r.Render(el); var e = new PngBitmapEncoder(); e.Frames.Add(BitmapFrame.Create(r)); using (var f = File.Create(Path.Combine(shots, (++shot).ToString("00") + " " + string.Concat(name.Where(c => char.IsLetterOrDigit(c) || c == ' ')) + ".png"))) e.Save(f); }
    static ProgressBar Bar(bool unknown) { return new ProgressBar { Height = 8, IsIndeterminate = unknown, Foreground = Wave, Background = Line, BorderThickness = new Thickness(0), Margin = new Thickness(0, 8, 0, 18) }; }
    Task<string> Busy(string step, string title, string text, Task work) { Lights(1, 1, 0, true); return Show(step, title, new Page[] { P(text), Bar(shots == null) }, new string[0], work.ContinueWith(t => { })); }
    /// Runs work behind a waiting page. False after an error, once the person has read it; 'retry' asks again.
    async Task<bool> Do(string step, string title, string text, Func<Task> work) {
        while (true) {
            var t = work(); await Busy(step, title, text, t); if (t.Status == TaskStatus.RanToCompletion) return true; if (t.IsCanceled) throw new OperationCanceledException();
            var e = t.Exception.GetBaseException(); Lights(0, 1, 1);
            if (await Show(step, "That did not work", new Page[] { P(e is Friendly ? e.Message : "Windows says: " + e.Message) }, new[] { "Try again", "Stop" }) == "Stop") return false;
        }
    }

    // --- the start page
    async Task Main() {
        if (demo == null && (RealPc.HotspotLeft || Helper.Redirected())) await Leftovers();
        while (true) {
            Lights(0, 1, 0); bool known = keys.All().Count > 0;
            var other = new[] { "Put firmware on my Ghost", "My Ghost lost its Wi-Fi" };
            var c = await Show(null, known ? "Your Ghost runs Ghostlight" : "Bring your Ghost back", known ? new Page[] { P("Send it a new version or your own firmware over Wi-Fi, or give it other Wi-Fi details.") } : new Page[] {
                P("Its original service is gone. This app gives your 2017 Destiny 2 Ghost new firmware over Wi-Fi, without opening it. It becomes a speaker with lights for your home."),
                P("You need this PC with Wi-Fi, your phone, and about 15 minutes.") }, known ? new[] { other[0], other[1], "Set up another Ghost" } : new[] { "Set up my Ghost", other[0] }, id: "Start");
            try { if (c == other[0]) await Upload(); else if (c == other[1]) await Rescue(); else await Install(); }
            catch (OperationCanceledException) { if (closing) return; }
            finally { busyWithGhost = false; }
            if (closing) return; if (shots != null && demo.Finished) { Close(); return; }
        }
    }
    async Task Leftovers() {
        await Do(null, "Tidying up", "The last run was cut off. This puts the PC's settings back. Windows may ask for permission.", async () => { if (Helper.Redirected()) { await pc.RedirectOn(); await pc.RedirectOff(); } await pc.HotspotOff(); });
    }
    async Task PutBack() { if (server != null) { server.Dispose(); server = null; } if (!changed) return; Exception bad = null; try { await pc.RedirectOff(); } catch (Exception e) { bad = e; } await pc.HotspotOff(); changed = false; if (bad != null) throw bad; }
    async Task Tidy() { if (!changed) return; await Do(null, "Putting this PC back", "Closing the hotspot and restoring your settings.", PutBack); }

    // --- 1. from the original firmware to Ghostlight
    async Task Install() {
        while (true) { var bad = pc.Problem(); if (bad == null) break; Lights(0, 1, 1); if (await Show(null, "This PC is not ready", new Page[] { P(bad) }, new[] { "Try again", "Back" }) == "Back") return; }
        Lights(0, 1, 0); var yes = new CheckBox { Content = P("This Ghost is mine, and I want to replace its firmware."), VerticalContentAlignment = VerticalAlignment.Top, Margin = new Thickness(0, 6, 0, 0) };
        if (await Show("Before you start", "There is no way back", new Page[] { P("This replaces the original firmware for good. The app cannot put the original back later."),
            P("Leave the Ghost plugged in while it installs."), yes }, new[] { "Continue", "Back" }, main: b => { b.IsEnabled = shots != null; yes.Click += (s, e) => b.IsEnabled = yes.IsChecked == true; }) == "Back") return;
        var wifi = await AskWifi("Step 1 of 5", "Which Wi-Fi will your Ghost use?"); if (wifi == null) return;
        var key = Bytes.Random(16); string pass = Bytes.EasyPassword(10); const string net = "GHOSTLIGHT-INSTALL"; changed = true;
        try {
            if (!await Do("Step 2 of 5", "Preparing this PC", "This PC opens its own small Wi-Fi network for the Ghost. Windows asks for your permission: choose *Yes*. Everything is put back at the end.", async () => {
                await pc.HotspotOn(net, pass); await pc.RedirectOn(); if (server != null) server.Dispose(); server = null;
                try { server = new UpdateServer(pc.Address, pc.WebPort, Package.Build(Asset("firmware.part"), wifi[0], wifi[1], key)); } catch (SocketException) { throw new Friendly("Another program on this PC uses the web port (80). Close it and try again."); } })) return;
            if (demo != null) demo.GhostArrives(server); keys.Remember(key, null);                                         // kept before the Ghost can have it: without this key nobody could update that Ghost
            while (!server.Asked.Task.IsCompleted) {
                Lights(0, 1, 0); var c = await Show("Step 3 of 5", "Wake the Ghost's setup mode", new Page[] { P("Find the small switch next to the Ghost's micro USB port. Keep the cable in and start with the switch *off*: all lights are out. Then slide it in time with the blue mark. The third time, *leave it on*."), Rhythm(), P("Within a minute, your phone should see a Wi-Fi network called *GHOST_COMPANION*. If it does not, switch the Ghost off for ten seconds and try again.") }, new[] { "My phone sees it", "Cancel" }, server.Asked.Task);
                if (c == "Cancel") return; if (c == "") break;
                Lights(1, 1, 0, true); var state = P("Waiting for the Ghost…", Soft); var watch = new DispatcherTimer { Interval = TimeSpan.FromSeconds(2) }; watch.Tick += async (s, e) => { var n = await Task.Run(() => pc.Guests()); if (n > 0) state.Text = "Something joined the hotspot. Waiting for it to ask for its update…"; }; watch.Start();
                try {
                    c = await Show("Step 4 of 5", "Connect the Ghost to this PC", new Page[] {
                        Numbered(1, P("On your phone, join the Wi-Fi *GHOST_COMPANION*. If the phone says there is no internet, stay connected.")), Numbered(2, P("In the phone's browser, open *192.168.0.1*")),
                        Numbered(3, P("Choose the network *" + net + "* and type this password:")), Secret(pass), Numbered(4, P("Tap *Connect to Network*. This page goes on by itself.")), state,
                        P("Page does not open? Switch off mobile data on the phone, and type the address with http:// in front.", Soft, 14) }, new[] { "-Back to setup mode", "Cancel" }, server.Asked.Task);
                } finally { watch.Stop(); }
                if (c == "Cancel") return;
            }
            busyWithGhost = true; Lights(1, 1, 1, true); var bar = Bar(false); var note = P("", Soft); var tick = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(300) }; int last = -1; var since = DateTime.UtcNow;
            tick.Tick += (s, e) => { bar.Value = 100.0 * server.Sent / server.Size; if (server.Sent != last) { last = server.Sent; since = DateTime.UtcNow; note.Text = ""; } else if (DateTime.UtcNow - since > TimeSpan.FromMinutes(3)) note.Text = "Nothing has moved for 3 minutes. The download is not complete, so the Ghost still has its original firmware. You may unplug it for ten seconds and plug it in again: it then asks once more."; }; tick.Start();
            try { await Show("Step 5 of 5", "Your Ghost is updating", new Page[] { P("*Do not unplug the Ghost* and leave this PC on. You don't have to do anything."), bar, note }, new string[0], server.Done.Task); } finally { tick.Stop(); }
            await Busy("Step 5 of 5", "Your Ghost is installing", "It has received everything and installs it by itself. *Do not unplug the Ghost.*", Task.Delay(demo != null ? 1500 : 25000));
        } finally { if (server != null && server.Sent == 0) keys.Forget(key); if (!closing) await Tidy(); }
        await Arrive(key, wifi[0]);
    }
    /// Waits for the Ghost on the home network. Its lights may take a moment: the first start is slow.
    async Task Arrive(byte[] key, string network) {
        while (true) {
            var look = Finder.Look(TimeSpan.FromMinutes(demo != null ? 1 : 5), stop.Token, only: demo != null ? demo.Home : null, except: keys.All().Where(g => !g.Key.SequenceEqual(key)).Select(g => g.Ip).ToList()); await Busy("Last step", "Waiting for your Ghost", "It restarts and joins *" + network.Replace("*", "") + "*. This can take up to 5 minutes. Your phone can go back to its normal Wi-Fi.", look); busyWithGhost = false;
            if (look.Status == TaskStatus.RanToCompletion && look.Result != null) { keys.Remember(key, look.Result.Ip); await Welcome(look.Result); return; }
            Lights(0, 1, 1); var c = await Show(null, "Your Ghost has not appeared yet", new Page[] { P("Two common reasons:"), P("*This PC is on another network* than the Ghost. Connect it to " + network.Replace("*", "") + " and look again."), P("*The Wi-Fi name or password was mistyped.* You can correct it here. The Ghost does not have to be opened for that.") }, new[] { "Look again", "Correct the Wi-Fi details", "Later" });
            if (c == "Later") return; if (c != "Look again") { await Rescue(key); return; }
        }
    }
    async Task Welcome(Found f) {
        Lights(1, 1, 0);
        while (await Show(null, "Your Ghost is back", new Page[] { P("It runs Ghostlight " + f.Version + " at the address *" + (demo != null ? "192.168.1.50" : f.Ip) + "*."), P("*Home Assistant* finds it by itself, as an ESPHome device: a speaker and three lights."), P("*Keep its key safe.* Only with this key can anybody change the firmware again. It is stored on this PC. Save a copy somewhere else too.") }, new[] { "Finish", "Save a copy of the key" }) != "Finish") {
            var d = new Microsoft.Win32.SaveFileDialog { FileName = "ghostlight-key.txt", Filter = "Text file|*.txt" }; if (d.ShowDialog(this) == true) File.Copy(keys.File, d.FileName, true);
        }
    }
    static Page Secret(string s) { var t = new TextBox { Text = s, IsReadOnly = true, FontFamily = Mono, FontSize = 28, BorderThickness = new Thickness(0), Background = Brushes.Transparent, Foreground = Ink, Padding = new Thickness(0), Margin = new Thickness(0) }; System.Windows.Automation.AutomationProperties.SetName(t, "Password"); return new Border { Background = Pale, Padding = new Thickness(16, 8, 16, 10), Margin = new Thickness(30, 0, 0, 14), HorizontalAlignment = HorizontalAlignment.Left, Child = t }; }
    /// On, off, on, off, on: lights up in time. The original firmware counts starts that last less than two seconds; three open its setup mode.
    Page Rhythm() {
        var words = new[] { "On", "Off", "On", "Off", "On, and\nleave it" }; var g = new UniformGrid { Rows = 1, Margin = new Thickness(0, 2, 0, 18) }; var cells = new List<Border>();
        foreach (var w in words) { var c = new Border { Height = 74, Margin = new Thickness(0, 0, 6, 0), Background = Brushes.White, BorderBrush = Line, BorderThickness = new Thickness(1), CornerRadius = new CornerRadius(3), Child = new TextBlock { Text = w, TextAlignment = TextAlignment.Center, HorizontalAlignment = HorizontalAlignment.Center, VerticalAlignment = VerticalAlignment.Center, FontSize = 14.5, FontWeight = FontWeights.SemiBold } }; cells.Add(c); g.Children.Add(c); }
        int n = shots != null ? 4 : -2; Action draw = () => { for (int i = 0; i < 5; i++) { bool on = i == Math.Min(n, 4); cells[i].Background = on ? Wave : Brushes.White; ((TextBlock)cells[i].Child).Foreground = on ? Brushes.White : Ink; } }; draw();
        var t = new DispatcherTimer { Interval = TimeSpan.FromSeconds(1.4) }; t.Tick += (s, e) => { n = n >= 9 ? -2 : n + 1; draw(); }; if (shots == null) { g.Loaded += (s, e) => t.Start(); g.Unloaded += (s, e) => t.Stop(); } return g;
    }
    async Task<string[]> AskWifi(string step, string title) {
        var name = new TextBox { Text = pc.HomeWifi() }; var hidden = new PasswordBox(); var open = new TextBox { Visibility = Visibility.Collapsed }; var show = new CheckBox { Content = "Show the password", Margin = new Thickness(0, -8, 0, 16) }; var wrong = P("", Red); if (shots != null) hidden.Password = "not a real password";
        show.Click += (s, e) => { bool on = show.IsChecked == true; if (on) open.Text = hidden.Password; else hidden.Password = open.Text; open.Visibility = on ? Visibility.Visible : Visibility.Collapsed; hidden.Visibility = on ? Visibility.Collapsed : Visibility.Visible; };
        while (true) {
            if (await Show(step, title, new Page[] { P("Usually your home Wi-Fi. The Ghost needs a 2.4 GHz network. Most routers have one under the same name."), Label("Wi-Fi name", name), name, Label("Wi-Fi password", hidden), hidden, open, show, wrong, P("The password goes from this PC to your Ghost and nowhere else.", Soft, 14) }, new[] { "Continue", "Back" }) == "Back") return null;
            var pass = show.IsChecked == true ? open.Text : hidden.Password; wrong.Text = Package.WifiProblem(name.Text, pass) ?? ""; if (wrong.Text == "") return new[] { name.Text, pass };
            foreach (UIElement x in new UIElement[] { name, hidden, open, show, wrong }) { var p = VisualTreeHelper.GetParent(x) as Panel; if (p != null) p.Children.Remove(x); }
        }
    }

    // --- 2. any firmware over Wi-Fi, for a Ghost that runs Ghostlight
    async Task Upload() {
        while (keys.All().Count == 0) {
            if (await Show(null, "This PC has no key for a Ghost", new Page[] { P("Only the owner's key can change a Ghost. It was made when the Ghost got Ghostlight, and is stored on the PC that was used."), P("If you saved a copy (*ghostlight-key.txt* or *ghost-key.json*), open it here. If your Ghost still has its original firmware, go back and choose *Set up my Ghost*.") }, new[] { "Open a key file", "Back" }) == "Back") return;
            var k = new Microsoft.Win32.OpenFileDialog { Filter = "Key files|*.txt;*.json" }; if (k.ShowDialog(this) == true && keys.Import(k.FileName) == 0) MessageBox.Show(this, "There is no Ghost key in that file.", "Ghostlight");
        }
        Lights(0, 1, 0); var ours = Asset("ghost.bin"); byte[] code = null; string name = null;
        while (code == null) {
            var c = await Show("Step 1 of 2", "Which firmware?", new Page[] { P("*Ghostlight " + Version + "* is the standard firmware: speaker, lights and Home Assistant."), P("*Your own firmware* is the file *ghost.bin* that build.py makes. The project's guide explains how to write an app.") }, new[] { "Choose my own file", "Ghostlight " + Version, "Back" }); if (c == "Back") return;
            if (c.StartsWith("Ghostlight ")) { code = ours; name = c; break; }
            string file = null; if (shots != null) File.WriteAllBytes(file = Path.Combine(shots, "my-ghost.bin"), ours); if (file == null) { var d = new Microsoft.Win32.OpenFileDialog { Filter = "Ghost firmware|*.bin" }; if (d.ShowDialog(this) != true) continue; file = d.FileName; }
            if (new FileInfo(file).Length > 16 << 20) { MessageBox.Show(this, "This file is too large to be Ghost firmware.", "Ghostlight"); continue; }
            var b = File.ReadAllBytes(file); bool risky; var bad = GhostLink.FileProblem(b, ours, out risky);
            if (bad != null) { Lights(0, 1, 1); var r = await Show("Step 1 of 2", risky ? "This could lock you out" : "This file does not fit", new Page[] { P(bad) }, risky ? new[] { "Choose another file", "Send it anyway" } : new[] { "Choose another file" }); Lights(0, 1, 0); if (r != "Send it anyway") continue; }
            code = b; name = Path.GetFileName(file);
        }
        Found f = null, now = null; string before = null;
        if (!await Do("Step 2 of 2", "Looking for your Ghost", "It must be plugged in and on the same network as this PC.", async () => { f = await Finder.Look(TimeSpan.FromSeconds(40), stop.Token, keys.All()[0].Ip, demo != null ? demo.Home : null); if (f == null) throw new Friendly("No Ghost with Ghostlight answered. Check that it is plugged in, and that this PC is on the same network."); })) return;
        before = f.Version; busyWithGhost = true; Lights(1, 1, 1, true); var bar = Bar(false); Keys.Ghost owner = null;
        while (true) {
            var work = Task.Run(async () => {
                for (int i = 0; ; i++) try { foreach (var k in keys.All()) using (var g = new GhostLink(f.Ip, Finder.Port)) if (g.Send(k.Key, code, n => Dispatcher.BeginInvoke((Action)(() => bar.Value = n)))) { owner = k; return; } throw new Friendly("This Ghost belongs to another key. Open the key file that was saved when it was set up."); } catch (IOException) { if (i == 3) throw; await Task.Delay(3000); }
            });
            await Show("Step 2 of 2", "Sending " + name, new Page[] { P("To the Ghost at " + f.Ip + ". Leave it plugged in. If the connection breaks, nothing changes on the Ghost."), bar }, new string[0], work.ContinueWith(t => { }), id: "Sending"); if (work.Status == TaskStatus.RanToCompletion) break;
            var e = work.Exception.GetBaseException(); Lights(0, 1, 1); if (await Show("Step 2 of 2", "The Ghost did not take it", new Page[] { P(e is Friendly ? e.Message : "The connection broke several times (" + e.Message + "). Move the Ghost closer to your router."), P("Nothing was changed on the Ghost.") }, new[] { "Try again", "Stop" }) == "Stop") return; Lights(1, 1, 1, true); bar = Bar(false);
        }
        uint crc = Bytes.Crc(GhostLink.Pad(code));
        while (true) {
            var look = Finder.Look(TimeSpan.FromMinutes(2.5), stop.Token, f.Ip, demo != null ? demo.Home : null, crc); await Busy("Step 2 of 2", "Your Ghost restarts", "It installs " + name + " and comes back in about half a minute. Leave it plugged in.", look); busyWithGhost = false; now = look.Status == TaskStatus.RanToCompletion ? look.Result : null; if (now != null) break;
            Lights(0, 1, 1); if (await Show(null, "Your Ghost has not come back", new Page[] { P("It received the firmware, but does not answer with it yet."), P("Unplug it for ten seconds, plug it in again and look once more. If your own firmware does not start, the recovery program inside can still take another one, but only over the serial pins.") }, new[] { "Look again", "Stop" }) == "Stop") return;
        }
        keys.Remember(owner.Key, now.Ip); Lights(1, 1, 0); await Show(null, "It runs", new Page[] { P("Your Ghost at *" + now.Ip + "* came back and confirms that it runs exactly the file you sent: *" + name + "*."), P("Version " + now.Version + (now.Version == before ? "" : ", before " + before) + ".", Soft) }, new[] { "Finish" }, id: "Upload done");
    }

    // --- 3. a Ghost with Ghostlight that cannot reach its Wi-Fi
    async Task Rescue(byte[] key = null) {
        if (key == null) { var all = keys.All(); if (all.Count > 1) { var pick = new ComboBox { ItemsSource = all.Select((g, i) => "Ghost " + (i + 1) + (g.Ip == null ? "" : ", last seen at " + g.Ip)).ToList(), SelectedIndex = 0, Padding = new Thickness(10, 8, 10, 8), Margin = new Thickness(0, 4, 0, 12) }; if (await Show(null, "Which Ghost?", new Page[] { pick }, new[] { "Continue", "Back" }) == "Back") return; key = all[pick.SelectedIndex].Key; } else key = all[0].Key; }
        while (true) { var bad = pc.Problem(); if (bad == null) break; if (await Show(null, "This PC is not ready", new Page[] { P(bad) }, new[] { "Try again", "Back" }) == "Back") return; }
        Lights(0, 1, 0); var wifi = await AskWifi("Step 1 of 2", "Which Wi-Fi should the Ghost use now?"); if (wifi == null) return; changed = true;
        try {
            if (!await Do("Step 2 of 2", "Preparing this PC", "This PC opens a network that only your Ghost knows.", () => pc.HotspotOn("GHOSTLIGHT-SETUP", GhostLink.SetupPassword(key)))) return;
            while (true) {
                Lights(1, 1, 0, true); var cancel = new CancellationTokenSource(); if (demo != null) demo.GhostAtHome(); var look = Finder.Look(TimeSpan.FromMinutes(15), cancel.Token, only: demo != null ? demo.Home : Enumerable.Range(2, 253).Select(i => "192.168.137." + i));
                var c = await Show("Step 2 of 2", "Restart your Ghost", new Page[] { P("Unplug the Ghost, plug it in again, and wait. It looks for this PC about every 3 minutes, so this can take a while."), Bar(shots == null) }, new[] { "-Cancel" }, look.ContinueWith(t => { })); cancel.Cancel(); if (c == "Cancel") return;
                Exception bad = null; if (look.Status == TaskStatus.RanToCompletion && look.Result != null) try { await Task.Run(() => { using (var g = new GhostLink(look.Result.Ip, Finder.Port)) if (!g.NewWifi(key, wifi[0], wifi[1])) throw new Friendly("This Ghost belongs to another key."); }); break; } catch (Exception e) { bad = e; }
                Lights(0, 1, 1); if (await Show(null, "The Ghost did not come", new Page[] { P(bad == null ? "It did not join within 15 minutes. Place it closer to this PC." : bad.Message) }, new[] { "Try again", "Stop" }) == "Stop") return;
            }
        } finally { if (!closing) await Tidy(); }
        await Arrive(key, wifi[0]);
    }

    async void OnClose(object s, System.ComponentModel.CancelEventArgs e) {
        if (closing) return; if (busyWithGhost && shots == null && MessageBox.Show(this, "Your Ghost is updating. If you close Ghostlight now, the update may not finish.\n\nClose anyway?", "Ghostlight", MessageBoxButton.YesNo, MessageBoxImage.Warning, MessageBoxResult.No) != MessageBoxResult.Yes) { e.Cancel = true; return; }
        closing = true; e.Cancel = true; stop.Cancel(); await Dispatcher.Yield(DispatcherPriority.Background); stage.Child = new Border { Padding = new Thickness(48, 40, 40, 32), Child = P("Putting this PC back…") };
        try { await PutBack(); } catch (Exception x) { if (shots == null) MessageBox.Show(this, x.Message, "Ghostlight"); } Application.Current.Shutdown();
    }
}
