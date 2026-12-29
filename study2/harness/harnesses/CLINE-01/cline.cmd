@echo off
REM Harness-only PATH shim. Uses frozen pin cli/dist/cli.mjs. Does not change npm lock.
"C:\Program Files\nodejs\node.exe" "%~dp0..\..\checkouts\CLINE-01\cli\dist\cli.mjs" %*
