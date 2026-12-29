/**
 * Windows-only environment shim. Official evals/test-helper.ts calls
 * fs.symlinkSync(repo node_modules -> TestRig temp dir). Junctions then make
 * `git add .` ingest the entire CLI node_modules and fail. Skipping the
 * optional bootstrap symlink keeps the fixture git repo as the eval files only.
 * Does not modify pin sources, prompts, or eval assertions.
 */
const fs = require("fs");

fs.symlinkSync = function symlinkSync() {
  return undefined;
};
