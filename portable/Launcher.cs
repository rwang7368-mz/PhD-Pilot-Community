// MIT. Single-file portable Windows x64 launcher.
using System;
using System.IO;
using System.IO.Compression;
using System.Diagnostics;
using System.Reflection;
using System.Security.Cryptography;
using System.Windows.Forms;
using System.Threading;
using System.Drawing;

class Launcher {
    static readonly string home = Path.Combine(Environment.GetEnvironmentVariable("LOCALAPPDATA") ?? Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"PhDPilotCommunity","portable");
    static Stream Resource(string name) {return Assembly.GetExecutingAssembly().GetManifestResourceStream(name);}
    static string Hash(Stream s) {
        using(var sha=SHA256.Create()) return BitConverter.ToString(sha.ComputeHash(s)).Replace("-","");
    }
    static void Run(string dir, string args, bool check) {
        var info=new ProcessStartInfo(Path.Combine(dir,"python.exe"),"-B -X utf8 "+args);
        info.WorkingDirectory=dir;
        info.UseShellExecute=false;
        info.CreateNoWindow=!check;
        info.EnvironmentVariables["HF_HUB_OFFLINE"]="1";
        info.EnvironmentVariables["HF_HUB_DISABLE_TELEMETRY"]="1";
        using(var child=Process.Start(info)) {
            child.WaitForExit();
            if(child.ExitCode!=0) throw new Exception("Python exited with code "+child.ExitCode);
        }
    }
    static void Prepare(string dir,bool silent) {
        var tmp=dir+"-"+Guid.NewGuid().ToString("N").Substring(0,8);
        Directory.CreateDirectory(tmp);
        Form window=null;
        try {
            var bar=new ProgressBar{Left=22,Top=67,Width=386,Height=12};
            var label=new Label{Left=20,Top=24,Width=395,Height=34,Text="正在校验内置运行环境和模型，无需联网…"};
            if(!silent) {
                Application.EnableVisualStyles();
                window=new Form{Text="PhD Pilot   /   免安装完整版",StartPosition=FormStartPosition.CenterScreen,
                    ClientSize=new Size(430,106),ControlBox=false,FormBorderStyle=FormBorderStyle.FixedDialog,
                    BackColor=Color.FromArgb(23,23,32),ForeColor=Color.White,Font=new Font("Microsoft YaHei UI",10)};
                window.Controls.Add(label);
                window.Controls.Add(bar);
                window.Show();
                Application.DoEvents();
            }
            using(var data=Resource("offline")) {
                if(Hash(data)!=Bundle.Sha) throw new InvalidDataException("内置运行包校验失败，请重新获取完整 EXE。");
                data.Position=0;
                using(var z=new ZipArchive(data)) {
                    long total=0,done=0;
                    foreach(var e in z.Entries) total+=e.Length;
                    foreach(var e in z.Entries) {
                        var p=Path.GetFullPath(Path.Combine(tmp,e.FullName));
                        if(!p.StartsWith(tmp+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase)) throw new InvalidDataException();
                        Directory.CreateDirectory(Path.GetDirectoryName(p));
                        e.ExtractToFile(p);
                        done+=e.Length;
                        int percent=(int)(done*100/total);
                        if(percent!=bar.Value) {
                            bar.Value=percent;
                            label.Text="首次启动，正在展开本地运行环境和模型   "+percent+"%";
                            if(!silent) Application.DoEvents();
                        }
                    }
                }
            }
            using(var data=Resource("project"))
            using(var archive=new ZipArchive(data)) archive.ExtractToDirectory(tmp);
            foreach(var pattern in new[]{"msvcp140*.dll","concrt140.dll","vcomp140.dll"})
                foreach(var dll in Directory.GetFiles(Path.Combine(tmp,"packages","PySide6"),pattern))
                    File.Copy(dll,Path.Combine(tmp,Path.GetFileName(dll)));
            Directory.Move(tmp,dir);
        } finally {
            if(window!=null) window.Dispose();
            if(Directory.Exists(tmp)) Directory.Delete(tmp,true);
        }
    }
    [STAThread]
    static int Main(string[] args) {
        bool check=args.Length>0 && (args[0]=="--check" || args[0]=="--models");
        try {
            if(!Environment.Is64BitOperatingSystem) throw new NotSupportedException("Windows x64 required");
            string id;
            using(var s=Resource("project")) id=Hash(s).Substring(0,10)+Bundle.Sha.Substring(0,6);
            string dir=Path.Combine(home,"1.2.2-"+id);
            using(var mutex=new Mutex(false,"Local\\PhDPilotCommunity-"+id)) {
                try {mutex.WaitOne();} catch(AbandonedMutexException) {}
                try {
                    if(!Directory.Exists(dir)) Prepare(dir,check);
                    else {
                        using(var data=Resource("offline"))
                        using(var z=new ZipArchive(data)) {
                            foreach(var file in z.Entries) {
                                if(!file.FullName.StartsWith("models/")) continue;
                                var dest=Path.Combine(dir,file.FullName);
                                if(!File.Exists(dest) || new FileInfo(dest).Length!=file.Length) {
                                    Directory.CreateDirectory(Path.GetDirectoryName(dest));
                                    file.ExtractToFile(dest,true);
                                }
                            }
                        }
                    }
                } finally {mutex.ReleaseMutex();}
            }
            Run(dir,check?"app\\offline_check.py":"app\\desktop.py",check);
            return 0;
        } catch(Exception e) {
            Console.Error.WriteLine(e.Message);
            if(!check) MessageBox.Show(e.Message+"\n请检查磁盘空间和文件完整性。","PhD Pilot Community");
            return 1;
        }
    }
}
