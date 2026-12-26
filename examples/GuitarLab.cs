// Windows launcher for a local checkout. Build with csc /target:winexe.
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

class GuitarLab {
    [STAThread]
    static int Main(string[] args) {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string output = Path.Combine(root, "output");
        bool test = Array.IndexOf(args, "--no-browser") >= 0;
        try {
            string file = Path.Combine(output, "runtime04.txt");
            string[] config = File.Exists(file) ? File.ReadAllLines(file) : new string[0];
            string python = Path.Combine(root, ".venv", "Scripts", "python.exe");
            if (!File.Exists(python) && config.Length > 0) python = config[0];
            if (!File.Exists(python)) throw new Exception("Missing local Python runtime. See README.md.");
            var start = new ProcessStartInfo(python,
                "-u -m guitar_poc.studio --models output/sources --library " +
                (test ? "output/qa-v08/library" : "output/my-songs") +
                " --demo play/index.html --moon output/moon-v08/index.html" +
                " --solos output/solos-v08/index.html" +
                " --review output/review-v08" + (test ? " --no-browser" : ""));
            start.WorkingDirectory = root;
            start.UseShellExecute = false;
            start.CreateNoWindow = true;
            start.RedirectStandardError = true;
            start.RedirectStandardOutput = true;
            start.EnvironmentVariables["PYTHONUTF8"] = "1";
            start.EnvironmentVariables["PYTHONDONTWRITEBYTECODE"] = "1";
            start.EnvironmentVariables["PYTHONPATH"] = Path.Combine(root,"src")+";"+Path.Combine(output,"deps");
            start.EnvironmentVariables["NUMBA_CACHE_DIR"] = Path.Combine(output, "numba");
            if (config.Length > 0) start.EnvironmentVariables["GUITAR_POC_CACHE"] = Path.Combine(output, "model-cache");
            start.EnvironmentVariables["HF_HUB_OFFLINE"] = "1";
            if (config.Length > 1) start.EnvironmentVariables["HF_HOME"] = config[1];
            using (Process app = Process.Start(start)) {
                string address = app.StandardOutput.ReadLine();
                if (test && address != null) Console.WriteLine(address);
                string error = app.StandardError.ReadToEnd();
                app.WaitForExit();
                if (app.ExitCode != 0) throw new Exception(error);
            }
            return 0;
        } catch (Exception e) {
            if (test) Console.Error.WriteLine(e.Message);
            else MessageBox.Show(e.Message, "DuskTab", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}
