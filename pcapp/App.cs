// The windows of the Ghostlight app. Each task is a plain sequence of pages: see Install, Upload and Rescue.
using System; using System.Collections.Generic; using System.IO; using System.Linq; using System.Net; using System.Net.Sockets; using System.Reflection; using System.Text; using System.Threading; using System.Threading.Tasks;
using System.Windows; using System.Windows.Controls; using System.Windows.Controls.Primitives; using System.Windows.Documents; using System.Windows.Input; using System.Windows.Media; using System.Windows.Media.Animation; using System.Windows.Media.Effects; using System.Windows.Media.Imaging; using System.Windows.Threading;
using Page = System.Windows.UIElement;

public class App : Window {
    // one colour for the light and one for the dark theme; the brushes stay the same objects and change colour in place
    static readonly Dictionary<SolidColorBrush, string[]> colours = new Dictionary<SolidColorBrush, string[]>();
    static SolidColorBrush Two(string light, string dark) { var b = new SolidColorBrush(); colours[b] = new[] { light, dark }; return b; }
    static readonly SolidColorBrush Ink = Two("#26282C", "#ECEEF2"), Soft = Two("#5C636E", "#A3ABB8"), Line = Two("#C9CED6", "#454B57"), Paper = Two("#FBFCFD", "#17191D"), Red = Two("#C4242A", "#FF8585"), Pale = Two("#EEF1FE", "#252C45"), Blue = Two("#4A67F0", "#93A5FF"), Card = Two("#FFFFFF", "#23262C");
    static readonly Brush Wave = B("#4A67F0"); static bool dark;
    static readonly FontFamily Head = new FontFamily("Bahnschrift, Segoe UI"), Text = new FontFamily("Segoe UI Variable Text, Segoe UI"), Mono = new FontFamily("Cascadia Mono, Consolas");
    static Brush B(string c) { var b = (SolidColorBrush)new BrushConverter().ConvertFromString(c); b.Freeze(); return b; }
    static byte[] Asset(string n) { using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream(n)) { var b = new byte[s.Length]; for (int i = 0; i < b.Length;) i += s.Read(b, i, b.Length - i); return b; } }
    static readonly string Version = Encoding.ASCII.GetString(Asset("version.txt")).Trim();

    readonly IPc pc; readonly Demo demo; readonly string shots; readonly Keys keys; readonly Border stage = new Border { Background = Paper }; readonly Image[] lamps = new Image[3];
    readonly GradientStop top = new GradientStop(Colors.White, 0), bottom = new GradientStop(Colors.White, 1); readonly string lookFile; bool ownTheme; Button langButton, themeButton;
    UpdateServer server; bool busyWithGhost, closing, changed; CancellationTokenSource stop = new CancellationTokenSource(); int shot; readonly string auto;

    [STAThread] public static int Main(string[] a) {
        if (a.Length == 3 && a[0] == "--helper") return Helper.Run(int.Parse(a[1]), a[2]);
        if (a.Length == 1 && a[0] == "--restore") { try { Helper.Off(); } catch (Exception) { return 1; } return 0; }
        if (a.Contains("--update-app") || a.Contains("--update-ghost")) Environment.CurrentDirectory = Path.GetTempPath();       // started by the old program, in the folder that the update has to move
        Lang.Load(Encoding.UTF8.GetString(Asset("texts.txt"))); Lang.Now = Lang.Usual(); bool first; using (new Mutex(true, "Local\\GhostlightApp" + string.Concat(a).Replace("\\", ""), out first)) {
            if (!first) { MessageBox.Show(Lang.T("Ghostlight is already open."), "Ghostlight"); return 0; }
            var app = new Application(); var w = new App(a.Contains("--demo"), a.Length >= 3 && a[1] == "--shots" ? a[2] : null, a.Length == 5 ? a[3] : null, a.Length == 5 ? a[4] : null, a.Contains("--update-app") ? "app" : a.Contains("--update-ghost") ? "ghost" : null);
            if (w.shots == null && !a.Contains("--demo")) { Log.Open("install-log.txt"); Log.Write("---- Installer starts, Ghostlight " + Build.App + ", firmware " + Encoding.ASCII.GetString(Asset("version.txt")).Trim() + ", Windows " + Environment.OSVersion.Version); AppDomain.CurrentDomain.UnhandledException += (s, e) => Log.Write("Crash", (Exception)e.ExceptionObject); }
            app.DispatcherUnhandledException += (s, e) => { e.Handled = true; Log.Write("Unexpected", e.Exception); if (w.shots != null) { File.WriteAllText(Path.Combine(w.shots, "error.txt"), e.Exception.ToString()); Environment.Exit(1); } MessageBox.Show(Lang.F("Something unexpected happened: {0}\n\nIf the Ghost is updating, leave it plugged in.", e.Exception.Message).ToString(), "Ghostlight"); };
            return app.Run(w);
        }
    }
    App(bool pretend, string shotsDir, string lang, string theme, string autoDo = null) {
        auto = autoDo; shots = shotsDir; demo = pretend ? new Demo() : null; pc = pretend ? (IPc)demo : new RealPc();
        keys = new Keys(pretend ? Path.Combine(Path.GetTempPath(), "ghostlight-demo-" + Guid.NewGuid().ToString("N"), "ghosts.txt") : Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "Ghostlight", "ghosts.txt"));
        lookFile = pretend ? null : Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "Ghostlight", "look.txt"); try { if (lookFile != null && File.Exists(lookFile)) { var l = File.ReadAllText(lookFile).Split(' '); lang = l[0]; theme = l[1]; } } catch (Exception) { }
        if (Lang.Codes.Contains(lang ?? "")) Lang.Now = lang; ownTheme = theme == "dark" || theme == "light"; dark = ownTheme ? theme == "dark" : WindowsIsDark();
        Title = pretend ? "Ghostlight (demonstration: no real Ghost, nothing is changed)" : "Ghostlight"; Width = 1040; Height = 720; MinWidth = 860; MinHeight = 600; Background = Paper; Foreground = Ink; FontFamily = Text; FontSize = 16; WindowStartupLocation = WindowStartupLocation.CenterScreen; UseLayoutRounding = true;
        Icon = Picture("icon.png");
        var g = new Grid(); g.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(0.72, GridUnitType.Star) }); g.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
        var word = Picture("word.png"); var shell = new Grid { Background = new LinearGradientBrush(new GradientStopCollection { top, bottom }, 90) };
        shell.Children.Add(new System.Windows.Shapes.Rectangle { Fill = Ink, OpacityMask = new ImageBrush(word), Height = 20, Width = 20.0 * word.PixelWidth / word.PixelHeight, HorizontalAlignment = HorizontalAlignment.Left, VerticalAlignment = VerticalAlignment.Top, Margin = new Thickness(32, 32, 0, 0) });
        var view = new Grid(); view.Children.Add(new Image { Source = Picture("ghost.png") }); for (int i = 0; i < 3; i++) view.Children.Add(lamps[i] = new Image { Source = Picture("lamp" + i + ".png"), Opacity = 0 });
        shell.Children.Add(new Viewbox { Child = view, MaxWidth = 460, Margin = new Thickness(24, 56, 24, 72) }); g.Children.Add(shell);
        var corner = new WrapPanel { HorizontalAlignment = HorizontalAlignment.Left, VerticalAlignment = VerticalAlignment.Bottom, Margin = new Thickness(32, 0, 16, 28) }; shell.Children.Add(corner);
        corner.Children.Add(langButton = Small(() => Lang.Name(Lang.Now), Languages)); corner.Children.Add(themeButton = Small(() => Lang.T(dark ? "Light theme" : "Dark theme"), () => { dark = !dark; ownTheme = true; Look(true); })); corner.Children.Add(Small(() => Lang.T("Report a problem"), Report)); Grid.SetColumn(stage, 1); g.Children.Add(stage); Content = g;
        Resources.Add(typeof(TextBox), Field(typeof(TextBox))); Resources.Add(typeof(PasswordBox), Field(typeof(PasswordBox))); Resources.Add(typeof(ScrollBar), System.Windows.Markup.XamlReader.Parse(Scroll)); Look(false);
        SourceInitialized += (s, e) => TitleBar(); Microsoft.Win32.SystemEvents.UserPreferenceChanged += (s, e) => Dispatcher.BeginInvoke((Action)(() => { if (!ownTheme && dark != WindowsIsDark()) { dark = !dark; Look(false); } }));
        Loaded += async (s, e) => { await Main(); }; Closing += OnClose;
    }
    // --- theme and language: both change at once, on the page that is open
    const string Scroll = "<Style xmlns='http://schemas.microsoft.com/winfx/2006/xaml/presentation' xmlns:x='http://schemas.microsoft.com/winfx/2006/xaml' TargetType='ScrollBar'><Setter Property='Width' Value='10'/><Setter Property='MinWidth' Value='10'/><Setter Property='Template'><Setter.Value><ControlTemplate TargetType='ScrollBar'><Track x:Name='PART_Track' IsDirectionReversed='True'><Track.Thumb><Thumb><Thumb.Template><ControlTemplate TargetType='Thumb'><Border CornerRadius='3' Margin='2,0' Background='{DynamicResource Line}'/></ControlTemplate></Thumb.Template></Thumb></Track.Thumb></Track></ControlTemplate></Setter.Value></Setter></Style>";
    [System.Runtime.InteropServices.DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr w, int what, ref int v, int size);
    static bool WindowsIsDark() { try { return (Microsoft.Win32.Registry.GetValue(@"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", "AppsUseLightTheme", 1) as int?) == 0; } catch (Exception) { return false; } }
    void TitleBar() { int on = dark ? 1 : 0; var h = new System.Windows.Interop.WindowInteropHelper(this).Handle; if (h != IntPtr.Zero) DwmSetWindowAttribute(h, 20, ref on, 4); }
    static Color C(string c) { return (Color)ColorConverter.ConvertFromString(c); }
    void Look(bool save) {
        foreach (var x in colours) x.Key.Color = C(x.Value[dark ? 1 : 0]); top.Color = C(dark ? "#4B5363" : "#F7F8FA"); bottom.Color = C(dark ? "#1E2128" : "#D3D8E0");
        Resources["Ink"] = B(Ink.Color.ToString()); Resources["Line"] = B(Line.Color.ToString()); Resources["Card"] = B(Card.Color.ToString()); TitleBar(); Retell(this);
        if (save && lookFile != null) try { Directory.CreateDirectory(Path.GetDirectoryName(lookFile)); File.WriteAllText(lookFile, Lang.Now + " " + (ownTheme ? dark ? "dark" : "light" : "windows")); } catch (Exception) { }
    }
    /// Every element with a text keeps in its Tag how to write it: this writes them all again.
    static void Retell(DependencyObject o) { var e = o as FrameworkElement; if (e != null && e.Tag is Action) ((Action)e.Tag)(); foreach (var c in LogicalTreeHelper.GetChildren(o).OfType<DependencyObject>().ToList()) Retell(c); }
    static T Told<T>(T e, Action tell) where T : FrameworkElement { e.Tag = tell; tell(); return e; }
    static Button Small(Func<string> text, Action act) { var b = Push("", false); b.FontSize = 14; b.Padding = new Thickness(12, 6, 12, 7); b.Margin = new Thickness(0, 6, 8, 0); b.BorderBrush = Soft; Told(b, () => b.Content = text()); b.Click += (s, e) => act(); return b; }
    void Report() {
        try { Log.Report(new[] { "Installer: " + Build.App + ", firmware " + Encoding.ASCII.GetString(Asset("version.txt")).Trim(), "Language: " + Lang.Now, "Keys on this PC: " + keys.All().Count }); } catch (Exception e) when (e is IOException || e is UnauthorizedAccessException) { MessageBox.Show(this, Lang.F("Windows says: {0}", e.Message).ToString(), "Ghostlight"); return; }
        if (MessageBox.Show(this, Lang.T("Your report file is in the Downloads folder. It holds no passwords, keys, addresses or names.\n\nTo get help, add it to a new issue on GitHub. Open GitHub now?"), "Ghostlight", MessageBoxButton.YesNo) == MessageBoxResult.Yes) System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(Log.Issues) { UseShellExecute = true });
    }
    void Languages() {
        var list = new StackPanel(); var p = new Popup { PlacementTarget = langButton, Placement = PlacementMode.Top, StaysOpen = false, AllowsTransparency = true, Child = new Border { Background = Card, BorderBrush = Line, BorderThickness = new Thickness(1), CornerRadius = new CornerRadius(3), Padding = new Thickness(4), Margin = new Thickness(0, 0, 0, 4), Child = list } }; p.Resources["Card"] = B(dark ? "#343944" : "#EEF1FE");
        foreach (var c in Lang.Codes) { var code = c; var b = Push("", false); b.Content = Lang.Name(c); b.BorderThickness = new Thickness(0); b.Margin = new Thickness(0); b.Padding = new Thickness(14, 7, 24, 8); b.HorizontalContentAlignment = HorizontalAlignment.Left; b.FontWeight = c == Lang.Now ? FontWeights.SemiBold : FontWeights.Normal; b.Click += (s, e) => { p.IsOpen = false; Lang.Now = code; Look(true); }; list.Children.Add(b); }
        p.IsOpen = true; list.Children[Lang.Codes.IndexOf(Lang.Now)].Focus();
    }
    static BitmapImage Picture(string n) { var i = new BitmapImage(); i.BeginInit(); i.CacheOption = BitmapCacheOption.OnLoad; i.StreamSource = new MemoryStream(Asset(n)); i.EndInit(); i.Freeze(); return i; }
    static Style Field(Type t) { var s = new Style(t); foreach (var p in new[] { new Setter(Control.PaddingProperty, new Thickness(10, 9, 10, 9)), new Setter(Control.BorderBrushProperty, new DynamicResourceExtension("Line")), new Setter(Control.BackgroundProperty, new DynamicResourceExtension("Card")), new Setter(Control.ForegroundProperty, new DynamicResourceExtension("Ink")), new Setter(t == typeof(TextBox) ? TextBoxBase.CaretBrushProperty : PasswordBox.CaretBrushProperty, new DynamicResourceExtension("Ink")), new Setter(Control.FontSizeProperty, 17.0), new Setter(FrameworkElement.MarginProperty, new Thickness(0, 5, 0, 16)) }) s.Setters.Add(p); return s; }

    // --- the Ghost on the left: outer lights, eye, red dot
    void Lights(double outer, double eye, double red, bool breathe = false) {
        var v = new[] { outer, eye, red };
        for (int i = 0; i < 3; i++) lamps[i].BeginAnimation(OpacityProperty, breathe && v[i] > 0 && SystemParameters.ClientAreaAnimation && shots == null ? new DoubleAnimation(0.15, v[i], TimeSpan.FromSeconds(1.3)) { AutoReverse = true, RepeatBehavior = RepeatBehavior.Forever, EasingFunction = new SineEase { EasingMode = EasingMode.EaseInOut } } : new DoubleAnimation(v[i], TimeSpan.FromSeconds(shots == null ? .3 : 0)));
    }

    // --- building blocks of a page
    static TextBlock P(Msg t, Brush c = null, double size = 16) { var b = new TextBlock { TextWrapping = TextWrapping.Wrap, Foreground = c ?? Ink, FontSize = size, LineHeight = size * 1.45, Margin = new Thickness(0, 0, 0, 14) }; return Put(b, t); }
    static TextBlock Put(TextBlock b, Msg t) { return Told(b, () => { b.Inlines.Clear(); var bold = false; foreach (var x in t.ToString().Split('*')) { b.Inlines.Add(new Run(x) { FontWeight = bold ? FontWeights.SemiBold : FontWeights.Normal }); bold = !bold; } }); }
    static Page Label(string t, Control target) { var l = new Label { Target = target, Padding = new Thickness(0), FontWeight = FontWeights.SemiBold, Foreground = Ink }; return Told(l, () => { l.Content = Lang.T(t); System.Windows.Automation.AutomationProperties.SetName(target, Lang.T(t)); }); }
    static Page Numbered(int n, Page c) { var g = new DockPanel { Margin = new Thickness(0, 0, 0, 2) }; var t = new TextBlock { Text = n.ToString(), FontFamily = Head, FontSize = 22, Foreground = Blue, Width = 30, Margin = new Thickness(0, -3, 0, 0) }; DockPanel.SetDock(t, Dock.Left); g.Children.Add(t); g.Children.Add(c); return g; }
    static Button Push(string t, bool main) {
        var b = new Button { Foreground = main ? Brushes.White : Ink, Background = main ? Wave : Brushes.Transparent, BorderBrush = main ? Wave : Line, BorderThickness = new Thickness(1), FontWeight = main ? FontWeights.SemiBold : FontWeights.Normal, FontSize = 16, Padding = new Thickness(20, 10, 20, 11), Margin = new Thickness(0, 10, 10, 0), Cursor = Cursors.Hand, IsDefault = main };
        var edge = new FrameworkElementFactory(typeof(Border), "edge"); foreach (var p in new[] { new[] { Border.BackgroundProperty, Control.BackgroundProperty }, new[] { Border.BorderBrushProperty, Control.BorderBrushProperty }, new[] { Border.BorderThicknessProperty, Control.BorderThicknessProperty }, new[] { Border.PaddingProperty, Control.PaddingProperty } }) edge.SetBinding(p[0], new System.Windows.Data.Binding { Path = new PropertyPath(p[1]), RelativeSource = System.Windows.Data.RelativeSource.TemplatedParent });
        edge.SetValue(Border.CornerRadiusProperty, new CornerRadius(3)); var c = new FrameworkElementFactory(typeof(ContentPresenter)); c.SetBinding(HorizontalAlignmentProperty, new System.Windows.Data.Binding("HorizontalContentAlignment") { RelativeSource = System.Windows.Data.RelativeSource.TemplatedParent }); c.SetValue(VerticalAlignmentProperty, VerticalAlignment.Center); c.SetValue(ContentPresenter.RecognizesAccessKeyProperty, true); edge.AppendChild(c); var tpl = new ControlTemplate(typeof(Button)) { VisualTree = edge };
        tpl.Triggers.Add(new Trigger { Property = IsMouseOverProperty, Value = true, Setters = { new Setter(Border.BackgroundProperty, main ? (object)B("#3A55D8") : new DynamicResourceExtension("Card"), "edge") } }); tpl.Triggers.Add(new Trigger { Property = IsEnabledProperty, Value = false, Setters = { new Setter(OpacityProperty, 0.45) } }); b.Template = tpl; return Told(b, () => b.Content = Lang.T(t));
    }
    /// Shows a page and waits for a button. The first button is the main one. 'until' ends the page by itself (answer: "").
    async Task<string> Show(string step, Msg title, IEnumerable<Page> body, string[] buttons, Task until = null, Action<Button> main = null, string id = null) {
        Log.Write("Page: " + title.Key);
        var done = new TaskCompletionSource<string>(); var dock = new DockPanel { Margin = new Thickness(48, 40, 40, 32), LastChildFill = true }; var row = new WrapPanel { Margin = new Thickness(0, 8, 0, 0) }; Button first = null;
        foreach (var t in buttons) { var b = Push(t.TrimStart('-'), first == null && !t.StartsWith("-")); if (first == null) first = b; b.Click += (s, e) => { Log.Write("Chosen: " + t.TrimStart('-')); done.TrySetResult(t.TrimStart('-')); }; row.Children.Add(b); }
        DockPanel.SetDock(row, Dock.Bottom); if (buttons.Length > 0) dock.Children.Add(row);
        var st = new StackPanel { MaxWidth = 560, HorizontalAlignment = HorizontalAlignment.Left }; if (step != null) st.Children.Add(P(step, Soft, 14)); var head = new TextBlock { FontFamily = Head, FontWeight = FontWeights.SemiBold, FontSize = 32, LineHeight = 37, TextWrapping = TextWrapping.Wrap, Margin = new Thickness(0, step == null ? 0 : -10, 0, 18) }; st.Children.Add(Told(head, () => head.Text = title.ToString())); foreach (var x in body) st.Children.Add(x);
        dock.Children.Add(new ScrollViewer { Content = st, VerticalScrollBarVisibility = ScrollBarVisibility.Auto, Focusable = false }); stage.Child = dock; if (main != null) main(first);
        if (until != null) { var u = until.ContinueWith(t => done.TrySetResult("")); }
        if (stop.IsCancellationRequested) throw new OperationCanceledException(); using (stop.Token.Register(() => done.TrySetCanceled())) {
            if (shots != null) { await Task.Delay(700); Snap(id ?? title.Key); if ((until == null || title.Key.StartsWith("Wake")) && buttons.Length > 0) return demo.Press(title.Key, buttons); }
            return await done.Task;
        }
    }
    void Snap(string name) { UpdateLayout(); var el = (FrameworkElement)Content; var r = new RenderTargetBitmap((int)(el.ActualWidth * 1.5), (int)(el.ActualHeight * 1.5), 144, 144, PixelFormats.Pbgra32); r.Render(el); var e = new PngBitmapEncoder(); e.Frames.Add(BitmapFrame.Create(r)); using (var f = File.Create(Path.Combine(shots, (++shot).ToString("00") + " " + string.Concat(name.Where(c => char.IsLetterOrDigit(c) || c == ' ')) + ".png"))) e.Save(f); }
    static ProgressBar Bar(bool unknown) { return new ProgressBar { Height = 8, IsIndeterminate = unknown, Foreground = Wave, Background = Line, BorderThickness = new Thickness(0), Margin = new Thickness(0, 8, 0, 18) }; }
    async Task<string> Busy(string step, string title, Msg text, Task work) {
        Lights(1, 1, 0, true); var note = P("", Soft, 14); var began = DateTime.UtcNow; var tick = new DispatcherTimer { Interval = TimeSpan.FromSeconds(1) };
        tick.Tick += (s, e) => { var t = DateTime.UtcNow - began; if (t.TotalSeconds >= 8) Put(note, Lang.F("Still working: {0}", t.ToString(@"m\:ss"))); }; if (shots == null) tick.Start();
        try { return await Show(step, title, new Page[] { P(text), Bar(shots == null), note }, new string[0], work.ContinueWith(t => { })); } finally { tick.Stop(); }
    }
    /// How far, and how long still
    static Msg HowFar(double percent, DateTime began) {
        var gone = (DateTime.UtcNow - began).TotalSeconds; if (percent < 5 || gone < 3) return Lang.F("{0} %", (int)percent); var left = gone * (100 - percent) / percent;
        return left > 75 ? Lang.F("{0} %, about {1} minutes left", (int)percent, (int)Math.Ceiling(left / 60)) : Lang.F("{0} %, about {1} seconds left", (int)percent, (int)Math.Ceiling(left / 5) * 5);
    }
    /// Copies the key where the person wants it, and says that it worked.
    void SaveKey() {
        var d = new Microsoft.Win32.SaveFileDialog { FileName = "ghostlight-key.txt", Filter = Lang.T("Text file") + "|*.txt" }; if (d.ShowDialog(this) != true) return;
        try { File.Copy(keys.File, d.FileName, true); MessageBox.Show(this, Lang.T("The copy of your key is saved."), "Ghostlight"); } catch (Exception e) { MessageBox.Show(this, Lang.F("The copy was not saved. Windows says: {0}", e.Message).ToString(), "Ghostlight"); }
    }
    /// Runs work behind a waiting page. False after an error, once the person has read it; 'retry' asks again.
    async Task<bool> Do(string step, string title, string text, Func<Task> work) {
        while (true) {
            var t = work(); await Busy(step, title, text, t); if (t.Status == TaskStatus.RanToCompletion) return true; if (t.IsCanceled) throw new OperationCanceledException();
            var e = t.Exception.GetBaseException(); Log.Write("Failed: " + title, e); Lights(0, 1, 1);
            if (await Show(step, "That did not work", new Page[] { P(e is Friendly ? ((Friendly)e).Text : Lang.F("Windows says: {0}", e.Message)) }, new[] { "Try again", "Stop" }) == "Stop") return false;
        }
    }

    // --- the start page
    async Task Main() {
        if (demo == null && (RealPc.HotspotLeft || Helper.Redirected())) await Leftovers();
        if (auto != null) {                                               // launched by the PC program to update itself or the Ghost: do the one thing, then close
            try { if (auto == "app") await RunOnPc(); else await Upload(); } catch (OperationCanceledException) { } catch (Exception x) { if (shots == null) MessageBox.Show(this, x.Message, "Ghostlight"); }
            Close(); return;
        }
        while (true) {
            Lights(0, 1, 0); bool known = keys.All().Count > 0;
            const string open = "Open Ghostlight on this PC", update = "Update my Ghost", wifi = "Give it another Wi-Fi", has = "My Ghost already has Ghostlight";
            var c = await Show(null, known ? "Your Ghost runs Ghostlight" : "Bring your Ghost back", known ? new Page[] { P("What would you like to do?") } : new Page[] {
                P("Its original service is gone. This app gives your 2017 Destiny 2 Ghost new software over Wi-Fi. You don't have to open it. It becomes a speaker with lights for your home."),
                P("You need this PC with Wi-Fi, your phone, and about 15 minutes.") }, known ? new[] { open, update, wifi, "-Set up another Ghost", "-My key" } : new[] { "Set up my Ghost", has }, id: "Start");
            try { if (c == open) await RunOnPc(); else if (c == "My key" || c == has) await MyKey(); else if (c == update) await Upload(); else if (c == wifi) await Rescue(); else await Install(); }
            catch (OperationCanceledException) { if (closing) return; }
            finally { busyWithGhost = false; }
            if (closing) return; if (shots != null && demo.Finished) { File.WriteAllLines(Path.Combine(shots, "untranslated.txt"), Lang.Missing); Close(); return; }
        }
    }
    async Task Leftovers() {
        await Do(null, "Tidying up", "The last run was cut off. This puts the PC's settings back. Windows may ask for permission.", async () => { if (Helper.Redirected()) { try { await pc.RedirectOn(); } catch (Friendly) when (!Helper.Redirected()) { } await pc.RedirectOff(); } await pc.HotspotOff(); });
    }
    async Task PutBack() { if (server != null) { server.Dispose(); server = null; } if (!changed) return; Exception bad = null; try { await pc.RedirectOff(); } catch (Exception e) { bad = e; } await pc.HotspotOff(); changed = false; if (bad != null) throw bad; }
    async Task Tidy() { if (!changed) return; await Do(null, "Putting this PC back", "Closing the hotspot and restoring your settings.", PutBack); }

    // --- the PC program (GhostlightCompanion.exe): the Destiny companion, lights and voice as a quiet background app
    string Companion() {
        var dir = Path.GetDirectoryName(System.Diagnostics.Process.GetCurrentProcess().MainModule.FileName);
        foreach (var p in new[] { Path.Combine(dir, "GhostlightCompanion.exe"), Path.Combine(dir, "GhostlightCompanion", "GhostlightCompanion.exe") })
            if (File.Exists(p)) return p;
        return null;
    }
    async Task RunOnPc() {
        if (shots == null) {                                              // the demo skips launching and just shows the result
            var exe = Companion();
            if (exe == null) { Lights(0, 1, 1); await Show(null, "Open Ghostlight on this PC", new Page[] { P("The PC program, GhostlightCompanion.exe, is not next to this app. Download Ghostlight again to get it.") }, new[] { "Back" }); return; }
            try { System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo(exe, "--install") { UseShellExecute = true }); }
            catch (Exception e) { Lights(0, 1, 1); await Show(null, "Open Ghostlight on this PC", new Page[] { P(Lang.F("Windows says: {0}", e.Message)) }, new[] { "Back" }); return; }
        }
        Lights(1, 1, 0); await Show(null, "Ghostlight runs on this PC", new Page[] { P("It now starts with Windows. Its window has opened, and its icon is next to the clock: click it for the volume and a quick message. If you do not see the icon, click the small arrow there.") }, new[] { "Finish" });
    }
    async Task MyKey() {
        while (true) {
            bool has = keys.All().Count > 0; Lights(0, 1, 0);
            var c = await Show(null, "My key", new Page[] { P(has ? "Your Ghost's key lives on this PC. Save a copy somewhere safe — on a new PC, restore it here. *Anyone with this file can change your Ghost.*"
                                                                 : "Your Ghost only obeys its owner's key. This PC does not have it yet. Open the copy you saved when the Ghost was set up (*ghostlight-key.txt*). *Anyone with this file can change your Ghost.*") },
                has ? new[] { "Save a copy", "Restore from a file", "I lost my key", "Back" } : new[] { "Restore from a file", "I lost my key", "Back" });
            if (c == "Back" || c == "" || shots != null) return;          // in the demo, stop at the screen: a file dialog cannot be shown
            if (c == "Save a copy") SaveKey(); else if (c == "I lost my key") { if (await NewKey()) return; }
            else { var k = new Microsoft.Win32.OpenFileDialog { Filter = Lang.T("Key files") + "|*.txt;*.json" }; if (k.ShowDialog(this) == true) MessageBox.Show(this, keys.Import(k.FileName) > 0 ? Lang.T("Your key is ready. You can update your Ghost now.") : Lang.T("There is no Ghost key in that file."), "Ghostlight"); }
        }
    }

    /// The owner lost the key: whoever holds the Ghost in their hands may give it a new one.
    async Task<bool> NewKey() {
        while (true) {
            Lights(0, 1, 0); if (await Show("Step 1 of 2", "Give your Ghost a new key", new Page[] { P("Hold the Ghost. Slide the small switch next to its micro USB port *off and on six times*. Leave it on for about two seconds each time, then leave it on."), P("Its red light and outer lights now take turns: it accepts a new key for 15 minutes. The old key stops working.") }, new[] { "Its lights take turns", "Back" }) != "Its lights take turns") return false;
            var cancel = new CancellationTokenSource(); byte[] key = null; string ip = null; Lights(1, 0, 1, true);
            var work = Task.Run(async () => {
                var end = DateTime.UtcNow.AddMinutes(4); var not = new HashSet<string>();
                while (key == null && DateTime.UtcNow < end && !cancel.IsCancellationRequested) {
                    var f = await Finder.Look(TimeSpan.FromSeconds(20), cancel.Token, null, demo != null ? demo.Home : null, null, not); if (f == null) { not.Clear(); continue; }
                    try { using (var g = new GhostLink(f.Ip, Finder.Port)) key = g.NewKey(k => keys.Remember(k, f.Ip)); ip = f.Ip; } catch (IOException e) { Log.Write("New key", e); }
                    if (key == null) not.Add(f.Ip);
                }
            });
            var c = await Show("Step 2 of 2", "Looking for your Ghost", new Page[] { P("It must be on the same network as this PC. This takes up to four minutes."), Bar(shots == null) }, new[] { "-Cancel" }, work.ContinueWith(t => { }), id: "New key search"); cancel.Cancel(); if (c == "Cancel") return false;
            if (key != null) { Lights(1, 1, 0); if (await Show(null, "Your Ghost has a new key", new Page[] { P("This PC can change your Ghost again. *Save a copy of the key*, for example on a USB stick.") }, new[] { "Save a copy", "Finish" }) == "Save a copy" && shots == null) SaveKey(); return true; }
            Lights(0, 1, 1); c = await Show(null, "No Ghost offered a new key", new Page[] { P("Did its red light and outer lights take turns? If not, slide the switch again, a little faster."), P("Does the Ghost no longer reach your Wi-Fi either? Then choose *It has no Wi-Fi*: it gets a new key and a new network in one go.") }, new[] { "Try again", "It has no Wi-Fi", "Stop" });
            if (c == "It has no Wi-Fi") { await Rescue(null, true); return true; } if (c == "Stop") return false;
        }
    }

    // --- 1. from the original firmware to Ghostlight
    async Task Install() {
        while (true) { var bad = pc.Problem(); if (bad == null) break; Lights(0, 1, 1); if (await Show(null, "This PC is not ready", new Page[] { P(bad) }, new[] { "Try again", "Back" }) == "Back") return; }
        Lights(0, 1, 0); var yes = new CheckBox { Content = P("This Ghost is mine, and I want to replace its software."), VerticalContentAlignment = VerticalAlignment.Top, Margin = new Thickness(0, 6, 0, 0) };
        if (await Show("Before you start", "There is no way back", new Page[] { P("This replaces the original software for good. The app cannot put the original back later."),
            P("Leave the Ghost plugged in while it installs."), yes }, new[] { "Continue", "Back" }, main: b => { b.IsEnabled = shots != null; yes.Click += (s, e) => b.IsEnabled = yes.IsChecked == true; }) == "Back") return;
        var wifi = await AskWifi("Step 1 of 5", "Which Wi-Fi will your Ghost use?"); if (wifi == null) return;
        await Task.Run(() => { try { pc.Describe(); } catch (Exception e) { Log.Write("Describe", e); } });
        var key = Bytes.Random(16); string pass = Bytes.EasyPassword(10); const string net = "GHOSTLIGHT-INSTALL"; changed = true;
        try {
            if (!await Do("Step 2 of 5", "Preparing this PC", "This PC opens its own small Wi-Fi network for the Ghost. Windows asks for your permission: choose *Yes*. Everything is put back at the end.", async () => {
                await pc.HotspotOn(net, pass); await pc.RedirectOn(); if (server != null) server.Dispose(); server = null;
                try { server = await UpdateServer.Open(pc.Address, pc.WebPort, Package.Build(Asset("firmware.part"), wifi[0], wifi[1], key)); }
                catch (SocketException e) { throw new Friendly(e.SocketErrorCode == SocketError.AddressNotAvailable ? "The hotspot opened, but not with its usual address. Restart the PC and try again." : "Another program on this PC uses the web port (80). Close it and try again."); } })) return;
            if (demo != null) demo.GhostArrives(server); keys.Remember(key, null);                                         // kept before the Ghost can have it: without this key nobody could update that Ghost
            while (!server.Asked.Task.IsCompleted) {
                Lights(0, 1, 0); var c = await Show("Step 3 of 5", "Wake the Ghost's setup mode", new Page[] { P("Find the small switch next to the Ghost's micro USB port. Keep the cable in.", null, 18), P("*Quickly slide it 3 times.* Off and back on counts as once.", null, 18), P("Within a minute, your phone should see a Wi-Fi network called *GHOST_COMPANION*."), P("*Not there?* Quickly slide the switch *10 times*. This resets the Ghost to its factory settings, and the network comes back.") }, new[] { "My phone sees it", "Cancel" }, server.Asked.Task);
                if (c == "Cancel") return; if (c == "") break;
                Lights(1, 1, 0, true); var state = P("Waiting for the Ghost…", Soft); bool joined = false; var opened = DateTime.UtcNow; DateTime? came = null;
                // a second owner waited ten minutes here: only a restart made the Ghost ask for its update
                var stuck = P("*Did you tap Connect to Network, and nothing happens?* Unplug the Ghost for ten seconds, then plug it in again. Nothing is installed yet, so this is safe."); stuck.Visibility = Visibility.Collapsed;
                var watch = new DispatcherTimer { Interval = TimeSpan.FromSeconds(2) }; int ticks = 0, lost = 0; var srv = server;
                watch.Tick += async (s, e) => {
                    if (ticks++ % 30 == 0) { var minute = ticks / 30; var now = await Task.Run(() => pc.State());
                        Log.Write("Step 4, minute " + minute + ": " + now); }
                    if (await pc.Keep()) { lost++; await srv.Reopen(); }
                    var n = await Task.Run(() => pc.Guests()); if (n.Length > 0 && n.All(x => x == "phone")) { joined = true; Put(state, Lang.F("A phone seems to have joined *{0}*. Only the Ghost goes there. Your phone stays on *GHOST_COMPANION*.", net)); } else if (n.Length > 0) { if (came == null) came = DateTime.UtcNow; joined = true; Put(state, "Something joined the hotspot. Waiting for it to ask for its update…"); } else if (joined) Put(state, "Waiting for the Ghost…");
                    if (stuck.Visibility != Visibility.Visible && (DateTime.UtcNow - opened > TimeSpan.FromMinutes(5) || came != null && DateTime.UtcNow - came > TimeSpan.FromMinutes(2))) { stuck.Visibility = Visibility.Visible; Log.Write("Step 4 is slow. A device joined the hotspot: " + (came != null) + ", hotspot closed by Windows: " + lost); stuck.UpdateLayout(); stuck.BringIntoView(); } }; watch.Start();
                try {
                    c = await Show("Step 4 of 5", "Connect the Ghost to this PC", new Page[] {
                        Numbered(1, P("On your phone, join the Wi-Fi *GHOST_COMPANION*. If the phone says there is no internet, stay connected.")), Numbered(2, P("In the phone's browser, open *192.168.0.1*")),
                        Numbered(3, P(Lang.F("Choose the network *{0}* and type this password:", net))), Secret(pass), P(Lang.F("Don't see *{0}* in the list? Type the name in by hand and choose WPA2.", net), Soft, 14), Numbered(4, P("Serial number empty? Type the 8 digits from the sticker on the back. *Sticker lost? Type 00000000.*")), Numbered(5, P("Tap *Connect to Network*. This page goes on by itself.")), state, stuck,
                        P("Page does not open? Switch off mobile data on the phone, and type the address with http:// in front.", Soft, 14) }, new[] { "-Back to setup mode", "Cancel" }, server.Asked.Task);
                } finally { watch.Stop(); }
                if (c == "Cancel") return;
            }
            busyWithGhost = true; Lights(1, 1, 1, true); var bar = Bar(false); var note = P("", Soft); var tick = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(300) }; var speed = P("", Soft); DateTime began = DateTime.MinValue; int last = -1; var since = DateTime.UtcNow;
            tick.Tick += (s, e) => { bar.Value = 100.0 * server.Sent / server.Size; if (server.Sent > 0 && began == DateTime.MinValue) began = DateTime.UtcNow; if (server.Sent > 0) Put(speed, HowFar(bar.Value, began)); if (server.Sent != last) { last = server.Sent; since = DateTime.UtcNow; Put(note, ""); } else if (DateTime.UtcNow - since > TimeSpan.FromMinutes(3)) Put(note, "Nothing has moved for 3 minutes. The download is not complete, so the Ghost still has its original software. You may unplug it for ten seconds and plug it in again: it then asks once more."); }; tick.Start();
            try { await Show("Step 5 of 5", "Your Ghost is updating", new Page[] { P("*Do not unplug the Ghost* and leave this PC on. You don't have to do anything."), bar, speed, note }, new string[0], server.Done.Task); } finally { tick.Stop(); }
            await Busy("Step 5 of 5", "Your Ghost is installing", "It has received everything and installs it by itself. *Do not unplug the Ghost.*", Task.Delay(demo != null ? 1500 : 25000));
        } finally { if (server != null && server.Sent == 0) keys.Forget(key); if (!closing) await Tidy(); }
        await Arrive(key, wifi[0]);
    }
    /// Waits for the Ghost on the home network. Its lights may take a moment: the first start is slow.
    async Task Arrive(byte[] key, string network) {
        while (true) {
            var look = Finder.Look(TimeSpan.FromMinutes(demo != null ? 1 : 5), stop.Token, only: demo != null ? demo.Home : null, except: keys.All().Where(g => !g.Key.SequenceEqual(key)).Select(g => g.Ip).ToList()); await Busy("Last step", "Waiting for your Ghost", Lang.F("It restarts and joins *{0}*. This can take up to 5 minutes. Your phone can go back to its normal Wi-Fi.", network.Replace("*", "")), look); busyWithGhost = false;
            if (look.Status == TaskStatus.RanToCompletion && look.Result != null) { keys.Remember(key, look.Result.Ip); await Welcome(look.Result); return; }
            Lights(0, 1, 1); var c = await Show(null, "Your Ghost has not appeared yet", new Page[] { P("Two common reasons:"), P(Lang.F("*This PC is on another network* than the Ghost. Connect it to {0} and look again.", network.Replace("*", ""))), P("*The Wi-Fi name or password was mistyped.* You can correct it here. The Ghost does not have to be opened for that.") }, new[] { "Look again", "Correct the Wi-Fi details", "Later" });
            if (c == "Later") return; if (c != "Look again") { await Rescue(key); return; }
        }
    }
    async Task Welcome(Found f) {
        Lights(1, 1, 0);
        bool can = shots != null || Companion() != null; const string open = "Open Ghostlight on this PC", save = "Save a copy of the key";
        if (await Show(null, "Your Ghost is back. Shall we count it?", new Page[] { P("We would like to know how many Ghosts came back to life. This adds one to a public number on GitHub. Nothing about you or your Ghost is sent.") }, new[] { "Yes, count my Ghost", "No, thanks" }) == "No, thanks") Counted("no");
        else if (demo == null) { var t = Task.Run((Action)Count); }                        // in the background: nobody waits for it
        while (true) {
            var c = await Show(null, "Your Ghost is back", new Page[] { P(Lang.F("It works, and runs Ghostlight {0}.", f.Version)), P("*Save a copy of its key*, for example on a USB stick. Only with this key can you change your Ghost later, on this PC or another one."), P("Do you use *Home Assistant*? It finds the Ghost by itself.", Soft) }, can ? new[] { open, save, "-Finish" } : new[] { "Finish", save });
            if (c == save) SaveKey(); else { if (c == open && shots == null) await RunOnPc(); return; }
        }
    }
    /// One download of a tiny file: GitHub counts those, and that is the number of Ghosts that are back.
    static void Count() {
        try {
            ServicePointManager.SecurityProtocol |= SecurityProtocolType.Tls12; using (var w = new WebClient()) { w.Headers["User-Agent"] = "Ghostlight"; w.DownloadData("https://github.com/iamslan/ghostlight/releases/download/counter/counted.txt"); }
            Counted("yes");
        } catch (Exception e) { Log.Write("Count", e); Counted("later"); }                // the PC program tries again: the person said yes
    }
    static void Counted(string s) { try { Directory.CreateDirectory(Log.Folder); File.WriteAllText(Path.Combine(Log.Folder, "counted.txt"), s); } catch (Exception e) { Log.Write("Counted", e); } }
    static Page Secret(string s) { var t = new TextBox { Text = s, IsReadOnly = true, FontFamily = Mono, FontSize = 28, BorderThickness = new Thickness(0), Background = Brushes.Transparent, Foreground = Ink, Padding = new Thickness(0), Margin = new Thickness(0) }; System.Windows.Automation.AutomationProperties.SetName(t, Lang.T("Password")); return new Border { Background = Pale, Padding = new Thickness(16, 8, 16, 10), Margin = new Thickness(30, 0, 0, 14), HorizontalAlignment = HorizontalAlignment.Left, Child = t }; }
    async Task<string[]> AskWifi(string step, string title) {
        var name = new TextBox { Text = pc.HomeWifi() }; var hidden = new PasswordBox(); var open = new TextBox { Visibility = Visibility.Collapsed }; var show = new CheckBox { Content = P("Show the password"), Margin = new Thickness(0, -8, 0, 4) }; var wrong = P("", Red); if (shots != null) hidden.Password = "not a real password";
        show.Click += (s, e) => { bool on = show.IsChecked == true; if (on) open.Text = hidden.Password; else hidden.Password = open.Text; open.Visibility = on ? Visibility.Visible : Visibility.Collapsed; hidden.Visibility = on ? Visibility.Collapsed : Visibility.Visible; };
        while (true) {
            if (await Show(step, title, new Page[] { P("Usually your home Wi-Fi. The Ghost needs a 2.4 GHz network with WPA2. Most routers have one under the same name. WPA3 alone does not work."), Label("Wi-Fi name", name), name, Label("Wi-Fi password", hidden), hidden, open, show, wrong, P("The password goes from this PC to your Ghost and nowhere else.", Soft, 14) }, new[] { "Continue", "Back" }) == "Back") return null;
            var pass = show.IsChecked == true ? open.Text : hidden.Password; var bad = Package.WifiProblem(name.Text, pass) ?? ""; Put(wrong, bad); if (bad == "") return new[] { name.Text, pass };
            foreach (UIElement x in new UIElement[] { name, hidden, open, show, wrong }) { var p = VisualTreeHelper.GetParent(x) as Panel; if (p != null) p.Children.Remove(x); }
        }
    }

    // --- 2. an update, or any firmware, over Wi-Fi, for a Ghost that runs Ghostlight
    async Task Upload() {
        while (keys.All().Count == 0) {
            if (await Show(null, "This PC has no key for a Ghost", new Page[] { P("Only the owner's key can change a Ghost. It is stored on the PC that set the Ghost up."), P("If you saved a copy (*ghostlight-key.txt* or *ghost-key.json*), open it here. If your Ghost still has its original software, go back and choose *Set up my Ghost*.") }, new[] { "Open a key file", "I lost my key", "Back" }) is var no && no != "Open a key file") { if (no == "I lost my key" && await NewKey()) continue; return; }
            var k = new Microsoft.Win32.OpenFileDialog { Filter = Lang.T("Key files") + "|*.txt;*.json" }; if (k.ShowDialog(this) == true && keys.Import(k.FileName) == 0) MessageBox.Show(this, Lang.T("There is no Ghost key in that file."), "Ghostlight");
        }
        Lights(0, 1, 0); var ours = Asset("ghost.bin"); byte[] code = null; string name = null;
        while (code == null) {
            var c = await Show("Step 1 of 2", "Update your Ghost", new Page[] { P(Lang.F("This installs *Ghostlight {0}* over Wi-Fi. It takes a few minutes. Your Wi-Fi and settings stay as they are.", Version)), P("Leave the Ghost plugged in."), P("Did you write your own software for the Ghost? Choose *Use my own file*.", Soft, 14) }, new[] { "Update now", "Use my own file", "Back" }); if (c == "Back") return;
            if (c == "Update now") { code = ours; name = "Ghostlight " + Version; break; }
            string file = null; if (shots != null) File.WriteAllBytes(file = Path.Combine(shots, "my-ghost.bin"), ours); if (file == null) { var d = new Microsoft.Win32.OpenFileDialog { Filter = Lang.T("Ghost firmware") + "|*.bin" }; if (d.ShowDialog(this) != true) continue; file = d.FileName; }
            if (new FileInfo(file).Length > 16 << 20) { MessageBox.Show(this, Lang.T("This file is too large to be Ghost firmware."), "Ghostlight"); continue; }
            var b = File.ReadAllBytes(file); bool risky; var bad = GhostLink.FileProblem(b, ours, out risky);
            if (bad != null) { Lights(0, 1, 1); var r = await Show("Step 1 of 2", risky ? "This could lock you out" : "This file does not fit", new Page[] { P(bad) }, risky ? new[] { "Choose another file", "Send it anyway" } : new[] { "Choose another file" }); Lights(0, 1, 0); if (r != "Send it anyway") continue; }
            code = b; name = Path.GetFileName(file);
        }
        Found f = null, now = null; string before = null;
        if (!await Do("Step 2 of 2", "Looking for your Ghost", "It must be plugged in and on the same network as this PC.", async () => { f = await Finder.Look(TimeSpan.FromSeconds(40), stop.Token, keys.All()[0].Ip, demo != null ? demo.Home : null); if (f == null) throw new Friendly("No Ghost with Ghostlight answered. Check that it is plugged in, and that this PC is on the same network."); })) return;
        before = f.Version; busyWithGhost = true; Lights(1, 1, 1, true); var bar = Bar(false); var speed = P("", Soft); DateTime began = DateTime.MinValue; Keys.Ghost owner = null;
        while (true) {
            var work = Task.Run(async () => {
                for (int i = 0; ; i++) try { foreach (var k in keys.All()) using (var g = new GhostLink(f.Ip, Finder.Port)) if (g.Send(k.Key, code, n => Dispatcher.BeginInvoke((Action)(() => { if (began == DateTime.MinValue || n < bar.Value) began = DateTime.UtcNow; bar.Value = n; Put(speed, HowFar(n, began)); })))) { owner = k; return; } throw new Friendly("This Ghost belongs to another key. Open the key file that was saved when it was set up."); } catch (IOException) { if (i == 3) throw; await Task.Delay(3000); }
            });
            await Show("Step 2 of 2", Lang.F("Sending {0}", name), new Page[] { P(Lang.F("To the Ghost at {0}. Leave it plugged in. If the connection breaks, nothing changes on the Ghost.", f.Ip)), bar, speed }, new string[0], work.ContinueWith(t => { }), id: "Sending"); if (work.Status == TaskStatus.RanToCompletion) break;
            var e = work.Exception.GetBaseException(); Lights(0, 1, 1); if (await Show("Step 2 of 2", "The Ghost did not take it", new Page[] { P(e is Friendly ? ((Friendly)e).Text : Lang.F("The connection broke several times ({0}). Move the Ghost closer to your router.", e.Message)), P("Nothing was changed on the Ghost.") }, new[] { "Try again", "Stop" }) == "Stop") return; Lights(1, 1, 1, true); bar = Bar(false); speed = P("", Soft); began = DateTime.MinValue;
        }
        uint crc = Bytes.Crc(GhostLink.Pad(code));
        while (true) {
            var look = Finder.Look(TimeSpan.FromMinutes(2.5), stop.Token, f.Ip, demo != null ? demo.Home : null, crc); await Busy("Step 2 of 2", "Your Ghost restarts", Lang.F("It installs {0} and comes back in about half a minute. Leave it plugged in.", name), look); busyWithGhost = false; now = look.Status == TaskStatus.RanToCompletion ? look.Result : null; if (now != null) break;
            Lights(0, 1, 1); if (await Show(null, "Your Ghost has not come back", new Page[] { P("It received the update, but does not answer yet."), P("Unplug it for ten seconds, plug it in again and look once more. If you sent your own file and it does not start, the Ghost can only be repaired over its serial pins.") }, new[] { "Look again", "Stop" }) == "Stop") return;
        }
        keys.Remember(owner.Key, now.Ip); Lights(1, 1, 0); await Show(null, "Your Ghost is updated", new Page[] { P(Lang.F("It came back and confirms that it runs *{0}*.", name)), P(now.Version == before ? Lang.F("Version {0}.", now.Version) : Lang.F("Version {0}, before {1}.", now.Version, before), Soft) }, new[] { "Finish" }, id: "Upload done");
    }

    // --- 3. a Ghost with Ghostlight that cannot reach its Wi-Fi
    async Task Rescue(byte[] key = null, bool lost = false) {
        if (key == null && !lost) { var all = keys.All(); if (all.Count > 1) { var pick = all.Select((g, i) => new RadioButton { Content = P(g.Ip == null ? Lang.F("Ghost {0}", i + 1) : Lang.F("Ghost {0}, last seen at {1}", i + 1, g.Ip)), IsChecked = i == 0, GroupName = "ghost" }).ToList(); if (await Show(null, "Which Ghost?", pick, new[] { "Continue", "Back" }) == "Back") return; key = all[pick.FindIndex(x => x.IsChecked == true)].Key; } else key = all[0].Key; }
        while (true) { var bad = pc.Problem(); if (bad == null) break; if (await Show(null, "This PC is not ready", new Page[] { P(bad) }, new[] { "Try again", "Back" }) == "Back") return; }
        Lights(0, 1, 0); var wifi = await AskWifi("Step 1 of 2", "Which Wi-Fi should the Ghost use now?"); if (wifi == null) return; changed = true;
        try {
            if (!await Do("Step 2 of 2", "Preparing this PC", "This PC opens a network that only your Ghost knows.", () => pc.HotspotOn("GHOSTLIGHT-SETUP", lost ? GhostLink.NewKeyPassword : GhostLink.SetupPassword(key)))) return;
            while (true) {
                Lights(1, 1, 0, true); var cancel = new CancellationTokenSource(); if (demo != null) demo.GhostAtHome(); var look = Finder.Look(TimeSpan.FromMinutes(15), cancel.Token, only: demo != null ? demo.Home : Enumerable.Range(2, 253).Select(i => "192.168.137." + i));
                var c = await Show("Step 2 of 2", "Restart your Ghost", new Page[] { P(lost ? "Slide the Ghost's switch off and on six times once more, then leave it on and wait. It looks for this PC about every 2 minutes." : "Unplug the Ghost, plug it in again, and wait. It looks for this PC about every 3 minutes, so this can take a while."), Bar(shots == null) }, new[] { "-Cancel" }, look.ContinueWith(t => { })); cancel.Cancel(); if (c == "Cancel") return;
                Exception bad = null; if (look.Status == TaskStatus.RanToCompletion && look.Result != null) try { await Task.Run(() => { if (lost && key == null) using (var g = new GhostLink(look.Result.Ip, Finder.Port)) if ((key = g.NewKey(k => keys.Remember(k, null))) == null) throw new Friendly("This Ghost is not offering a new key. Slide its switch off and on six times."); using (var g = new GhostLink(look.Result.Ip, Finder.Port)) if (!g.NewWifi(key, wifi[0], wifi[1])) throw new Friendly("This Ghost belongs to another key."); }); break; } catch (Exception e) { bad = e; Log.Write("New Wi-Fi", e); }
                Lights(0, 1, 1); if (await Show(null, "The Ghost did not come", new Page[] { P(bad == null ? "It did not join within 15 minutes. Place it closer to this PC." : bad is Friendly ? ((Friendly)bad).Text : bad.Message) }, new[] { "Try again", "Stop" }) == "Stop") return;
            }
        } finally { if (!closing) await Tidy(); }
        await Arrive(key, wifi[0]);
    }

    async void OnClose(object s, System.ComponentModel.CancelEventArgs e) {
        if (closing) return; if (busyWithGhost && shots == null && MessageBox.Show(this, Lang.T("Your Ghost is updating. If you close Ghostlight now, the update may not finish.\n\nClose anyway?"), "Ghostlight", MessageBoxButton.YesNo, MessageBoxImage.Warning, MessageBoxResult.No) != MessageBoxResult.Yes) { e.Cancel = true; return; }
        closing = true; e.Cancel = true; stop.Cancel(); await Dispatcher.Yield(DispatcherPriority.Background); stage.Child = new Border { Padding = new Thickness(48, 40, 40, 32), Child = P("Putting this PC back…") };
        try { await PutBack(); } catch (Exception x) { if (shots == null) MessageBox.Show(this, x.Message, "Ghostlight"); } Application.Current.Shutdown();
    }
}
