#if PREVIEW
using System;
using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;

partial class Setup {
    void Snapshot(string directory,string name) {
        var grid=UI<Grid>("Surface");
        grid.Measure(new Size(900,586));
        grid.Arrange(new Rect(0,0,900,586));
        grid.UpdateLayout();
        var bitmap=new RenderTargetBitmap(900,586,96,96,PixelFormats.Pbgra32);
        bitmap.Render(grid);
        var png=new PngBitmapEncoder();
        png.Frames.Add(BitmapFrame.Create(bitmap));
        using(var file=File.Create(Path.Combine(directory,name+".png"))) png.Save(file);
    }
    void Preview(string[] args) {
        Extract();
        if(!File.Exists(Path.Combine(temp,@"app\gpt-commands\.claude\skills\login\SKILL.md")))throw new FileNotFoundException();
        for(int i=0;i<4;i++) Console.WriteLine(Jobs[i]+" "+Installed(i));
        var target=args[0];
        Snapshot(target,"settings");
        existing=false;
        model.ItemsSource=null;
        if(model.Items.Count==5){model.Items.RemoveAt(0);effort.Items.RemoveAt(0);}
        model.SelectedIndex=0;effort.SelectedIndex=0;
        UI<CheckBox>("Shortcut").IsChecked=true;
        Welcome();Snapshot(target,"welcome");
        buildAot=true;
        ShowPage(1,"Подготовка системы","Проверяем компоненты и устанавливаем недостающие. Windows может запросить разрешение.","Устанавливаем…","");
        next.IsEnabled=false;
        Progress(4,"Готовим окружение Python и пакеты LiteLLM. При первом запуске это может занять несколько минут.");
        Snapshot(target,"install");
        Accounts("Введите код только на auth.openai.com/codex/device. После подтверждения аккаунт добавится автоматически.");
        UI<TextBox>("Code").Text="DEMO-0000";
        Text("AccountTitle","Вход в ChatGPT");
        login.Content="Открыть страницу входа  ↗";next.IsEnabled=false;secondary.Visibility=Visibility.Collapsed;
        Snapshot(target,"login");
        Finish(); Snapshot(target,"finish");
        Clean();
    }
}
#endif
