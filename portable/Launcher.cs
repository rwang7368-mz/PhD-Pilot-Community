// MIT. The executable embeds only project files. Runtime downloads are hash checked.
using System;
using System.IO;
using System.IO.Compression;
using System.Diagnostics;
using System.Net;
using System.Reflection;
using System.Security.Cryptography;
using System.Windows.Forms;
using System.Threading;

class Launcher {
    static readonly string home = Path.Combine(Environment.GetEnvironmentVariable("LOCALAPPDATA") ?? Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"PhDPilotCommunity","portable");
    static string Hash(Stream s) {
        using(var sha=SHA256.Create()) return BitConverter.ToString(sha.ComputeHash(s)).Replace("-","");
    }
    static void Fetch(string url,string path,string digest) {
        using(var web=new WebClient()) web.DownloadFile(url,path);
        using(var f=File.OpenRead(path)) if(Hash(f)!=digest) throw new InvalidDataException("SHA256 mismatch: "+Path.GetFileName(path));
    }
    static void Run(string dir,string args,bool hidden) {
        var info=new ProcessStartInfo(Path.Combine(dir,"python.exe"),"-B -X utf8 "+args);
        info.WorkingDirectory=dir;
        info.UseShellExecute=false;
        info.CreateNoWindow=hidden;
        using(var child=Process.Start(info)) {
            child.WaitForExit();
            if(child.ExitCode!=0) throw new Exception("Python exited with code "+child.ExitCode);
        }
    }
    static void Prepare(string dir) {
        Console.WriteLine("首次启动正在下载并校验 Python 和依赖（约 200 MB），请保持网络连接。");
        ServicePointManager.SecurityProtocol=SecurityProtocolType.Tls12;
        var tmp=dir+"-"+Guid.NewGuid().ToString("N");
        Directory.CreateDirectory(tmp);
        try {
            var archive=Path.Combine(tmp,"runtime.zip");
            Fetch("https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip",archive,"9E35319BFFEDAB8B36AD44D8F377CB4F1733BCEC257A0B6D04D94F01486DDB38");
            ZipFile.ExtractToDirectory(archive,tmp);
            File.Delete(archive);
            var pip=Path.Combine(tmp,"pip.whl");
            Fetch("https://files.pythonhosted.org/packages/3f/06/3e4420302363fbb71be3c7f35ce042f54bfca330e3e66b3a2e3c4cca579f/pip-26.2.2-py3-none-any.whl",pip,"FD7F4DFA8190E014013B9F08F3E973F4E4C26FFD179A204895533A7254813A70");
            using(var zip=Assembly.GetExecutingAssembly().GetManifestResourceStream("project"))
            using(var z=new ZipArchive(zip)) z.ExtractToDirectory(tmp);
            string path=Path.Combine(tmp,"python313._pth");
            File.WriteAllText(path,"python313.zip\n.\npip.whl\n");
            Run(tmp,"-m pip --isolated --disable-pip-version-check install --only-binary=:all: --no-deps --no-compile --require-hashes --target packages -r portable/windows.lock",false);
            File.Delete(pip);
            foreach(var dll in Directory.GetFiles(Path.Combine(tmp,"packages","pywin32_system32"),"*.dll"))
                File.Copy(dll,Path.Combine(tmp,Path.GetFileName(dll)));
            File.WriteAllText(path,"python313.zip\n.\npackages\npackages\\win32\npackages\\win32\\lib\npackages\\pywin32_system32\napp\n");
            Run(tmp,"-c \"import desktop,win32cred,pyaudiowpatch,soxr,onnxruntime,faster_whisper,docx,openpyxl,pypdf\"",false);
            Directory.Move(tmp,dir);
        } finally {
            if(Directory.Exists(tmp)) Directory.Delete(tmp,true);
        }
    }
    [STAThread]
    static int Main(string[] args) {
        try {
            Console.OutputEncoding=new System.Text.UTF8Encoding(false);
            if(!Environment.Is64BitOperatingSystem) throw new NotSupportedException("Windows x64 required");
            string id;
            using(var s=Assembly.GetExecutingAssembly().GetManifestResourceStream("project")) id=Hash(s).Substring(0,16);
            string dir=Path.Combine(home,"1.0.2-"+id);
            using(var mutex=new Mutex(false,"Local\\PhDPilotCommunity-"+id)) {
                try {mutex.WaitOne();} catch(AbandonedMutexException) {}
                try {if(!Directory.Exists(dir)) Prepare(dir);} finally {mutex.ReleaseMutex();}
            }
            var mode=args.Length==0?"":args[0];
            if(mode=="--check") {Console.WriteLine("Runtime OK");return 0;}
            if(mode=="--models") {Run(dir,"app\\get_model.py",false);return 0;}
            Console.WriteLine("PhD Pilot Community 运行中，请保留此窗口。");
            Run(dir,"app\\desktop.py",true);
            return 0;
        } catch(Exception e) {
            Console.Error.WriteLine(e.Message);
            if(args.Length==0) MessageBox.Show(e.Message+"\n请检查网络和可用空间后重试。","PhD Pilot Community");
            return 1;
        }
    }
}
