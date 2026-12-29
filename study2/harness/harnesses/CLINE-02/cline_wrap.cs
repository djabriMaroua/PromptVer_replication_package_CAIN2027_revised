using System;
using System.Diagnostics;
class C {
  static int Main(string[] args) {
    var bun = @"<ANON>\.bun\bin\bun.exe";
    var cli = @"<ANON>\externalvalidation\_work\checkouts\CLINE-02\apps\cli\src\index.ts";
    var psi = new ProcessStartInfo(bun);
    psi.UseShellExecute = false;
    psi.Arguments = "--conditions=development \"" + cli + "\"";
    foreach (var a in args) {
      psi.Arguments += a.IndexOf(' ') >= 0 ? " \"" + a + "\"" : " " + a;
    }
    var p = Process.Start(psi);
    if (p == null) return 1;
    p.WaitForExit();
    return p.ExitCode;
  }
}
