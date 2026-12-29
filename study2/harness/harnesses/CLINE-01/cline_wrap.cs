using System;
using System.Diagnostics;
class C {
  static int Main(string[] args) {
    var node = @"C:\Program Files\nodejs\node.exe";
    var cli = @"<ANON>\externalvalidation\_work\checkouts\CLINE-01\cli\dist\cli.mjs";
    var psi = new ProcessStartInfo(node);
    psi.UseShellExecute = false;
    psi.Arguments = "\"" + cli + "\"";
    foreach (var a in args) {
      psi.Arguments += a.IndexOf(' ') >= 0 ? " \"" + a + "\"" : " " + a;
    }
    var p = Process.Start(psi);
    if (p == null) return 1;
    p.WaitForExit();
    return p.ExitCode;
  }
}
