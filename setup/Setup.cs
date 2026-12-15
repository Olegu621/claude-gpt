using System;
using System.IO;
using System.IO.Compression;
using System.Diagnostics;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Markup;
using Microsoft.Win32;

[assembly: AssemblyTitle("OpenCodex Setup")]
[assembly: AssemblyVersion("2.0.0.0")]
[assembly: AssemblyProduct("OpenCodex")]
[assembly: AssemblyCompany("Olegu621")]

partial class Setup {
    static readonly string Home = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
    static readonly string Root = Path.Combine(Home, @".config\litellm");
    static readonly string Bin = Path.Combine(Home, @".local\bin");
    static readonly string Launcher = Path.Combine(Bin, "claude-gpt.cmd");
    static readonly string Chat = Path.Combine(Root, "chat.py");
    static readonly string PythonW = Path.Combine(Root, @".venv\Scripts\pythonw.exe");
    static readonly string Python = Path.Combine(Root, @".venv\Scripts\python.exe");
    static readonly string Slots = Path.Combine(Root, @"chatgpt\accounts");
    static readonly string Profile = Path.Combine(Home, @".claude\settings.gpt.json");
    static readonly string Device = "https://auth.openai.com/codex/device";
    static readonly string[] Models = {"gpt-6.3-astra","gpt-6.2-astra","gpt-6.2-sol","gpt-6.1-terra"};
    static readonly string[] Efforts = {"high","medium","low","xhigh","max"};
    static readonly string[] PageNames = {"Настройки","Установка","Аккаунты","Готово"};
    static readonly string[] Jobs = {"Python 3.13 и Tk","Git для Windows","Node.js","Claude Code","LiteLLM и профиль GPT","Команды и ярлык"};
    bool existing = File.Exists(Profile) && File.Exists(Launcher) && File.Exists(Python)
        && File.Exists(Path.Combine(Root,"enroll.pyw")) && Directory.Exists(Slots);
    readonly bool managed = File.Exists(Path.Combine(Root,".claude-gpt-managed"));
    readonly string temp = Path.Combine(Path.GetTempPath(), "ClaudeGPT-" + Guid.NewGuid().ToString("N"));
    Window win;
    Button next, secondary, login;
    ComboBox model, effort;
    int page, job;
    bool working, authenticating;
    volatile bool closing, stopRequested;
    Process auth;
    string selectedModel, selectedEffort;
    bool makeShortcut, buildAot;
    T UI<T>(string name) where T:class { return (T)win.FindName(name); }
    void Text(string id, string value) { UI<TextBlock>(id).Text=value; }
    static Brush ColorOf(string hex) {return (Brush)new BrushConverter().ConvertFromString(hex);}
    static Stream Asset(string name) {return Assembly.GetExecutingAssembly().GetManifestResourceStream(name);}
    static int Count() {
        return !Directory.Exists(Slots) ? 0 : Directory.GetFiles(Slots,"account*.json")
            .Count(f=>Regex.IsMatch(Path.GetFileName(f), @"^account\d+\.json$"));
    }
    void DrawArt() {
        var art=UI<Canvas>("Art");
        for(int i=0;i<27;i++) {
            double y=456+i*4;
            var curve=new System.Windows.Shapes.Path();
            var geo=new StreamGeometry();
            using(var g=geo.Open()){
                g.BeginFigure(new Point(-30,y+39),false,false);
                g.BezierTo(new Point(47,y+44-i*2),new Point(76,y-122+i*4),
                           new Point(171,y-43+i*2),true,false);
                g.BezierTo(new Point(238,y+8+i*2),new Point(240,417+i*3),
                           new Point(298,363+i*5),true,false);
            }
            curve.Data=geo; curve.Stroke=ColorOf("#81DFB6"); curve.Opacity=.20+.009*i;
            curve.StrokeThickness=.85; art.Children.Add(curve);
        }
    }
    void Steps() {
        var panel=UI<StackPanel>("Steps");
        panel.Children.Clear();
        for(int i=0;i<4;i++){
            var row=new StackPanel{Orientation=Orientation.Horizontal,Height=33};
            var dot=new Border{Width=30,Height=30,CornerRadius=new CornerRadius(15),
                Background=ColorOf(i<page?"#245F4C":i==page?"#B1F2C7":"#21453E"),
                Child=new TextBlock{Text=i<page?"✓":(i+1).ToString(),FontWeight=FontWeights.SemiBold,
                    HorizontalAlignment=HorizontalAlignment.Center,VerticalAlignment=VerticalAlignment.Center,
                    Foreground=ColorOf(i==page?"#11382D":"#C5E4D9")}};
            row.Children.Add(dot);
            row.Children.Add(new TextBlock{Text=PageNames[i], Margin=new Thickness(13,0,0,0),
                FontSize=16,VerticalAlignment=VerticalAlignment.Center,
                FontWeight=i==page?FontWeights.SemiBold:FontWeights.Normal,
                Foreground=ColorOf(i==page?"#FFFFFF":"#AFCEC5")});
            panel.Children.Add(row);
            if(i<3)panel.Children.Add(new Border{Width=1,Height=19,
                Margin=new Thickness(15,0,0,0),HorizontalAlignment=HorizontalAlignment.Left,
                Background=ColorOf("#427D68")});
        }
    }
    void ShowPage(int n,string title,string hint,string action,string alt) {
        page=n; Steps();
        Text("Kicker","ШАГ  0"+(n+1)+"   /   04");
        Text("TitleText",title); Text("Description",hint);
        string[] ids={"Preferences","ProgressPage","Accounts","Finish"};
        for(int i=0;i<4;i++) UI<StackPanel>(ids[i]).Visibility=n==i?Visibility.Visible:Visibility.Collapsed;
        next.Content=action; secondary.Content=alt;
        next.IsEnabled=true; secondary.Visibility=alt==""?Visibility.Collapsed:Visibility.Visible;
    }
    void Welcome() {
        UI<CheckBox>("Aot").Visibility=(existing&&!managed)||File.Exists(Path.Combine(Root,@"aot\claude.aot.exe"))?Visibility.Collapsed:Visibility.Visible;
        ShowPage(0,existing?"Настроим OpenCodex":"Установим OpenCodex",
            existing?"Профиль найден. Вы можете сменить модель и уровень рассуждения, сохранив подключённые аккаунты.":
            "Выберите стартовые настройки для Claude Code. Позже их можно изменить командами /model и /effort.",
            existing?(managed?"Обновить и продолжить":"Продолжить  →"):"Установить  →","Отмена");
        bool patched=File.Exists(Path.Combine(Root,@"aot\claude.aot.exe"))||File.Exists(Path.Combine(Home,@".clawgod\aot-2.1.346\claude.aot.exe"));
        Text("NoteTitle",existing?"Подключено аккаунтов: "+Count()+(patched?"   ·   ClawGod 2.1.346":""):"Что установится");
        Text("Note",existing?(managed?"Обновим компоненты этой установки. Ваши ключи и аккаунты останутся на компьютере.":
            "Сохраним плагины и команды текущей установки. Файлы входа останутся на этом компьютере."):
            "LiteLLM и локальный профиль. Если не хватает Python, Git, Node.js или Claude Code, мастер установит их через WinGet.");
    }
    void Progress(int current, string info) {
        job=current;
        var panel=UI<StackPanel>("Tasks"); panel.Children.Clear();
        for(int i=0;i<Jobs.Length;i++){
            var row=new DockPanel{Height=31};
            var mark=new TextBlock{Text=i<current?"✓":i==current?"●":"○",Width=26,
                Foreground=ColorOf(i<=current?"#147455":"#93A59F"),FontSize=16};
            row.Children.Add(mark);
            var label=new TextBlock{Text=i<current?"Готово":i==current?"В процессе":"Ожидание",
                Foreground=ColorOf(i<=current?"#167354":"#72807C"),FontSize=13};
            DockPanel.SetDock(label,Dock.Right); row.Children.Add(label);
            string taskName=i==4 && buildAot ? "LiteLLM, ClawGod и профиль GPT":Jobs[i];
            row.Children.Add(new TextBlock{Text=taskName,FontWeight=i==current?FontWeights.SemiBold:FontWeights.Normal});
            panel.Children.Add(row);
        }
        UI<ProgressBar>("Meter").Value=100.0*current/Jobs.Length;
        Text("ProgressNote",info);
    }
    void Accounts(string note) {
        ShowPage(2,"Подключите ChatGPT","Каждый вход добавляет один аккаунт. Выбранный сейчас аккаунт останется активным.","Продолжить  →","Позже");
        Text("AccountTitle","Подключено аккаунтов: "+Count());
        UI<TextBox>("Code").Text=Count()==0?"—":"✓";
        login.Content=Count()==0?"Войти через ChatGPT":"+  Добавить аккаунт";
        login.IsEnabled=true;
        next.IsEnabled=Count()>0;
        if(Count()>0)secondary.Visibility=Visibility.Collapsed;
        Text("LoginNote",note);
    }
    void Finish() {
        bool ready=Count()>0;
        ShowPage(3,ready?"Всё готово":"Профиль установлен",
            ready?"Аккаунтов в профиле: "+Count()+". Терминал доступен по команде "+(File.Exists(Path.Combine(Bin,"opencodex-cli.cmd"))?"opencodex-cli":"claude-gpt")+".":
            "Вход можно завершить при первом запуске. Для этого понадобится аккаунт ChatGPT с доступом к Codex.",
            ready?(File.Exists(Chat)?"Открыть чат  ↗":"Запустить OpenCodex  ↗"):"Открыть вход","Закрыть");
        Text("FinishNote",(File.Exists(Path.Combine(Root,"panel.py")) ? "Откройте настройки через /settings. " : "")+"Команда /login добавит аккаунт. Вставляйте скриншоты через Ctrl+V в Windows Terminal или Alt+V.");
    }
    void Continue() {
        if(working||authenticating) return;
        if(page<=1) {
            selectedModel=existing && model.SelectedIndex==0?"keep":Models[model.SelectedIndex-(existing?1:0)];
            selectedEffort=existing && effort.SelectedIndex==0?"keep":Efforts[effort.SelectedIndex-(existing?1:0)];
            makeShortcut=UI<CheckBox>("Shortcut").IsChecked==true;
            buildAot=UI<CheckBox>("Aot").Visibility==Visibility.Visible && UI<CheckBox>("Aot").IsChecked==true;
            ShowPage(1,"Подготовка системы","Проверяем компоненты и устанавливаем недостающие. Windows может запросить разрешение.","Устанавливаем…","");
            working=true; stopRequested=false; next.IsEnabled=false;
            Task.Run((Action)Install);
        } else if(page==2) Finish();
        else {
            try {
                if(Count()>0 && File.Exists(Chat)) Process.Start(new ProcessStartInfo(PythonW,"-I "+Quote(Chat)){
                    UseShellExecute=false,CreateNoWindow=true,WorkingDirectory=Root});
                else Process.Start(new ProcessStartInfo(Count()>0?Launcher:Path.Combine(Bin,"claude-gpt-login.cmd")){
                    UseShellExecute=true,WorkingDirectory=Home});
                win.Close();
            } catch { Text("FinishNote","Не удалось открыть приложение. Запустите claude-gpt из нового окна PowerShell."); }
        }
    }
    Setup(){
        using(var input=Asset("Wizard.xaml")) win=(Window)XamlReader.Load(input);
        using(var input=Asset("fox.png")){
            var bitmap=new System.Windows.Media.Imaging.BitmapImage();
            bitmap.BeginInit();
            bitmap.CacheOption=System.Windows.Media.Imaging.BitmapCacheOption.OnLoad;
            bitmap.StreamSource=input;
            bitmap.EndInit();
            bitmap.Freeze();
            UI<System.Windows.Controls.Image>("Fox").Source=bitmap;
            win.Icon=bitmap;
        }
        win.Width=Math.Min(916,SystemParameters.WorkArea.Width-12);
        win.Height=Math.Min(626,SystemParameters.WorkArea.Height-12);
        next=UI<Button>("Next"); secondary=UI<Button>("Secondary"); login=UI<Button>("Login");
        model=UI<ComboBox>("Model"); effort=UI<ComboBox>("Effort");
        if(existing){model.Items.Add("Оставить текущую");effort.Items.Add("Оставить текущий");}
        foreach(string value in new[]{"GPT-6.3 Astra","GPT-6.2 Astra","GPT-6.2 Sol","GPT-6.1 Terra"})model.Items.Add(value);
        foreach(string value in new[]{"Высокий","Средний","Низкий","Очень высокий","Максимальный"})effort.Items.Add(value);
        model.SelectedIndex=0; effort.SelectedIndex=0;
        UI<CheckBox>("Shortcut").IsChecked=!existing;
        next.Click+=(o,e)=>Continue();
        secondary.Click+=(o,e)=>{if(page==2)Finish();else if(page==1)Welcome();else win.Close();};
        login.Click+=(o,e)=>{if(authenticating)Browser();else StartLogin();};
        win.Closing+=(o,e)=>{
            if(working){
                e.Cancel=true;
                if(MessageBox.Show(win,"Остановить установку после текущего компонента? Уже установленные программы останутся на компьютере.","OpenCodex",MessageBoxButton.YesNo,MessageBoxImage.Question)==MessageBoxResult.Yes){
                    stopRequested=true;
                    Text("ProgressNote","Завершаем текущий компонент и останавливаем установку…");
                }
                return;
            }
            closing=true;
            try{if(auth!=null&&!auth.HasExited)auth.Kill();}catch{}
        };
        DrawArt(); Welcome();
    }
    [STAThread] static void Main(string[] args) {
        bool first;
        using(var mutex=new Mutex(true,@"Local\ClaudeGPTSetupDesktop",out first)) {
            if(!first){MessageBox.Show("Мастер уже открыт.","OpenCodex");return;}
            try {
                var app=new Application();
                var setup=new Setup();
#if PREVIEW
                setup.Preview(args);
#else
                app.Run(setup.win);
                setup.Clean();
#endif
            } catch(Exception ex) {
#if PREVIEW
                Console.Error.WriteLine(ex); Environment.ExitCode=1;
#else
                MessageBox.Show("Не удалось запустить мастер. Проверьте .NET Framework 4.8 и доступ к папке временных файлов.\n"+ex.GetType().Name,"OpenCodex");
#endif
            }
        }
    }
}
