@echo off
REM Harness-only PATH shim. Frozen bun launch of pin apps/cli/src/index.ts.
set "BUN=<ANON>\.bun\bin\bun.exe"
set "CLI=<ANON>\externalvalidation\_work\checkouts\CLINE-02\apps\cli\src\index.ts"
"%BUN%" --conditions=development "%CLI%" %*
