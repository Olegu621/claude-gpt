using System;
using System.IO;
using System.IO.Compression;
using System.Diagnostics;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using Microsoft.Win32;

partial class Setup {
    static string Quote(string value){return "\""+value+"\"";}
    static string Find(string name){
        var dirs = (Environment.GetEnvironmentVariable("PATH")??"").Split(';');
        foreach(var dir in dirs.Concat(new[]{Bin,Path.Combine(Home,@"AppData\Local\Microsoft\WinGet\Links")})){
            try{
                string folder=dir.Trim().Trim('"');
                if(!Path.IsPathRooted(folder))continue;
                foreach(string ext in new[]{".exe",".cmd",".bat"}){
                    var path=Path.Combine(folder,name+ext);
                    if(File.Exists(path))return path;
                }
            }catch(ArgumentException){}
        }
        return null;
    }
    static void RefreshPath() {
        string machine=Environment.GetEnvironmentVariable("Path",EnvironmentVariableTarget.Machine)??"";
        string user=Environment.GetEnvironmentVariable("Path",EnvironmentVariableTarget.User)??"";
        Environment.SetEnvironmentVariable("PATH",Environment.ExpandEnvironmentVariables(machine+";"+user+";"+Environment.GetEnvironmentVariable("PATH")));
    }
    static ProcessStartInfo Command(string file,string args,string cwd) {
        var info=new ProcessStartInfo(file,args){UseShellExecute=false,CreateNoWindow=true,
            WorkingDirectory=cwd,RedirectStandardOutput=true,RedirectStandardError=true};
        info.EnvironmentVariables["LITELLM_LOCAL_MODEL_COST_MAP"]="True";
        info.EnvironmentVariables["PIP_DISABLE_PIP_VERSION_CHECK"]="1";
        info.EnvironmentVariables["PYTHONUTF8"]="1";
        return info;
    }
    static int Run(string file,string args,string directory) {
        using(var p=new Process{StartInfo=Command(file,args,directory)}){
            p.OutputDataReceived+=(s,e)=>{};
            p.ErrorDataReceived+=(s,e)=>{};
            p.Start(); p.BeginOutputReadLine();p.BeginErrorReadLine();
            p.WaitForExit();return p.ExitCode;
        }
    }
    string Interpreter() {
        if(File.Exists(Python) && Run(Python,"-I -c \"import tkinter,sys; assert sys.version_info[:2]==(3,13)\"",temp)==0)
            return Python;
        string key=@"SOFTWARE\Python\PythonCore\3.13\InstallPath";
        foreach(string hive in new[]{"HKEY_CURRENT_USER","HKEY_LOCAL_MACHINE"}){
            string location=Registry.GetValue(hive+@"\"+key,"ExecutablePath",null) as string;
            if(!String.IsNullOrEmpty(location) && File.Exists(location) && Run(location,"-I -c \"import tkinter,venv\"",temp)==0) return location;
        }
        var py=Find("py");
        if(py!=null && Run(py,"-3.13 -I -c \"import tkinter,venv\"",temp)==0)return py;
        var python=Find("python");
        if(python!=null && python.IndexOf("WindowsApps",StringComparison.OrdinalIgnoreCase)<0 &&
            Run(python,"-I -c \"import tkinter,venv,sys; assert sys.version_info[:2]==(3,13)\"",temp)==0)return python;
        return null;
    }
    bool Installed(int i) {
        if(i==0)return Interpreter()!=null;
        if(i==1)return Find("git")!=null;
        if(i==2){
            string node=Find("node");
            return node!=null && Run(node,"-e \"process.exit(parseInt(process.versions.node)>=24||parseInt(process.versions.node)==22&&parseInt(process.versions.node.split('.')[1])>=19?0:1)\"",temp)==0;
        }
        return Find("clawgod")!=null || Find("claude")!=null || File.Exists(Path.Combine(Root,@"aot\claude.aot.exe"));
    }
    void Update(int id,string note) {
        if(stopRequested)throw new OperationCanceledException();
        win.Dispatcher.Invoke(new Action(()=>Progress(id,note)));
    }
    void Extract(){
        Directory.CreateDirectory(temp);
        using(var zip=new ZipArchive(Asset("Payload.zip"),ZipArchiveMode.Read)){
            foreach(var item in zip.Entries){
                string path=Path.GetFullPath(Path.Combine(temp,item.FullName));
                if(!path.StartsWith(temp+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))
                    throw new InvalidDataException();
                Directory.CreateDirectory(Path.GetDirectoryName(path));
                item.ExtractToFile(path,true);
            }
        }
    }
    void Clean() {
        try {
            if(!Directory.Exists(temp))return;
            using(var zip=new ZipArchive(Asset("Payload.zip"),ZipArchiveMode.Read)){
                foreach(var entry in zip.Entries){
                    string path=Path.GetFullPath(Path.Combine(temp,entry.FullName));
                    if(path.StartsWith(temp+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))
                        File.Delete(path);
                }
            }
            foreach(var sub in Directory.GetDirectories(temp,"*",SearchOption.AllDirectories).OrderByDescending(d=>d.Length))
                Directory.Delete(sub,false);
            Directory.Delete(temp,false);
        }catch{}
    }
    void Install() {
        string fault="Проверьте доступ к временной папке и свободное место.";
        try{
            Extract();
            if(!existing && !managed && (File.Exists(Profile)||File.Exists(Launcher)||
                (Directory.Exists(Root)&&Directory.GetFileSystemEntries(Root).Any(x=>Path.GetFileName(x)!=".venv")))){
                fault="Найдена другая конфигурация LiteLLM. Мастер сохранил её без изменений. Проверьте раздел установки в README.";
                throw new InvalidOperationException();
            }
            string[] ids={"Python.Python.3.13","Git.Git","OpenJS.NodeJS.LTS","Anthropic.ClaudeCode"};
            for(int i=0;i<ids.Length;i++){
                Update(i,"Проверяем компоненты на компьютере…");
                fault="Не удалось проверить "+Jobs[i]+". Проверьте установку компонента и повторите попытку.";
                if(Installed(i))continue;
                string winget=Find("winget");
                if(winget==null){
                    fault="Установите «Установщик приложений» из Microsoft Store для доступа к WinGet и перезапустите мастер.";
                    throw new InvalidOperationException();
                }
                Update(i,"WinGet устанавливает "+Jobs[i]+". Если Windows запросит подтверждение, проверьте издателя пакета.");
                fault="Не удалось установить "+Jobs[i]+". Проверьте сеть и WinGet. Пакет "+ids[i]+".";
                string flags="install --exact --id "+ids[i]+" --source winget --silent --disable-interactivity";
                if(i==0)flags+=" --scope user";
                int rc=Run(winget,flags,temp);
                RefreshPath();
                if(!Installed(i)){fault+=" Код "+rc+".";throw new InvalidOperationException();}
            }
            bool preserve=existing&&!managed;
            Update(4,preserve?"Применяем выбранные настройки, сохраняя текущую установку.":"Готовим окружение Python и пакеты LiteLLM. При первом запуске это может занять несколько минут.");
            fault="Не удалось настроить профиль. Проверьте доступ к PyPI, Python 3.13 и место на диске. Повторите установку.";
            string python=Interpreter();
            string args=(String.Equals(Path.GetFileName(python),"py.exe",StringComparison.OrdinalIgnoreCase)?"-3.13 ":"")
                +"-I "+Quote(Path.Combine(temp,@"setup\configure.py"))+" "+selectedModel+" "+selectedEffort+(preserve?" existing":" install");
            if(Run(python,args,temp)!=0 || !File.Exists(Launcher)||!File.Exists(Profile))throw new InvalidOperationException();
            if(buildAot && !preserve){
                Update(4,"Загружаем официальный пакет и собираем ClawGod. Проверяем контрольные суммы файлов.");
                fault="Не удалось собрать ClawGod. Проверьте сеть и свободное место или вернитесь назад и снимите флажок сборки.";
                if(Run(Python,"-I "+Quote(Path.Combine(temp,@"setup\optional_aot.py")),temp)!=0)throw new InvalidOperationException();
            }
            Update(5,"Проверяем команды запуска…");
            fault="Не удалось добавить папку команд в PATH или создать ярлык. Повторите без ярлыка.";
            if(!preserve){
                string path=Environment.GetEnvironmentVariable("Path",EnvironmentVariableTarget.User)??"";
                if(!path.Split(';').Any(d=>String.Equals(Environment.ExpandEnvironmentVariables(d).TrimEnd('\\'),Bin,StringComparison.OrdinalIgnoreCase))){
                    Environment.SetEnvironmentVariable("Path",(path.Length>0?path.TrimEnd(';')+";":"")+Bin,EnvironmentVariableTarget.User);
                    RefreshPath();
                }
            }
            if(makeShortcut){
                  bool gui=File.Exists(Chat);
                  string link=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),gui?"Claude GPT Chat.lnk":"Claude GPT.lnk");
                if(!File.Exists(link)){
                    dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
                    dynamic shortcut=shell.CreateShortcut(link);
                    shortcut.TargetPath=gui?PythonW:Launcher;shortcut.WorkingDirectory=Home;
                    if(gui)shortcut.Arguments="-I "+Quote(Chat);
                    shortcut.Description="Claude GPT";
                    string icon=Path.Combine(Root,"ClaudeGPT.ico");
                    if(!File.Exists(icon)){
                        using(var source=Asset("ClaudeGPT.ico"))
                        using(var dest=File.Open(icon,FileMode.CreateNew))source.CopyTo(dest);
                    }
                    shortcut.IconLocation=icon+",0";
                    shortcut.Save();
                }
            }
            if(stopRequested)throw new OperationCanceledException();
            win.Dispatcher.Invoke(new Action(()=>{
                working=false;
                Accounts("Для нового аккаунта мастер покажет одноразовый код и откроет страницу входа OpenAI. Пароль вводите только в браузере.");
            }));
        }catch(OperationCanceledException){
            win.Dispatcher.Invoke(new Action(()=>{working=false;win.Close();}));
        }catch(Exception){
            win.Dispatcher.Invoke(new Action(()=>{
                working=false;
                if(stopRequested){win.Close();return;}
                Text("TitleText","Установка приостановлена");
                Text("Description",fault);
                Text("ProgressNote","После исправления нажмите «Повторить». Можно также вернуться к выбору настроек.");
                next.Content="Повторить";next.IsEnabled=true;
                secondary.Visibility=Visibility.Visible;secondary.Content="Назад";
            }));
        }
    }
    void Browser(){
        try{Process.Start(new ProcessStartInfo(Device){UseShellExecute=true});}
        catch{Text("LoginNote","Откройте вручную https://auth.openai.com/codex/device и введите код там.");}
    }
    void StartLogin(){
        authenticating=true;
        login.IsEnabled=false; next.IsEnabled=false; secondary.Visibility=Visibility.Collapsed;
        login.Content="Получаем код…"; UI<TextBox>("Code").Text="···";
        Text("AccountTitle","Вход в ChatGPT");
        Text("LoginNote","Запрашиваем одноразовый код у OpenAI. Не передавайте код другим людям.");
        Task.Run((Action)LoginWorker);
    }
    void LoginWorker(){
        string outcome="Вход не завершён. Закройте другие окна входа, проверьте интернет и повторите попытку.";
        try{
            var info=Command(Python,"-I -u "+Quote(Path.Combine(temp,@"app\enroll.pyw"))+" --wizard",Root);
            using(var child=new Process{StartInfo=info}){
                if(closing)return;
                child.ErrorDataReceived+=(s,e)=>{};
                child.Start();auth=child;child.BeginErrorReadLine();
                if(closing){child.Kill();return;}
                string line;
                while((line=child.StandardOutput.ReadLine())!=null){
                    if(closing)return;
                    if(Regex.IsMatch(line,@"^code [a-zA-Z0-9-]{5,24}$")){
                        string code=line.Substring(5);
                        win.Dispatcher.Invoke(new Action(()=>{
                            UI<TextBox>("Code").Text=code;
                            login.Content="Открыть страницу входа  ↗";login.IsEnabled=true;
                            Text("LoginNote","Введите код только на auth.openai.com/codex/device. После подтверждения аккаунт добавится автоматически.");
                            Browser();
                        }));
                    }else if(line=="duplicate"){
                        outcome="Этот аккаунт уже подключён. Выберите другой аккаунт в браузере и повторите попытку.";
                    }else if(line=="ok"){
                        outcome="Аккаунт добавлен. Подключите следующий или нажмите «Продолжить».";
                    }
                }
                child.WaitForExit();
            }
        }catch(Exception){}
        finally{
            auth=null;
            if(!closing)win.Dispatcher.BeginInvoke(new Action(()=>{authenticating=false; Accounts(outcome);}));
        }
    }
}
