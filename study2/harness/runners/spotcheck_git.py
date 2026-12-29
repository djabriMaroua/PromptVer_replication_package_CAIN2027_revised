#!/usr/bin/env python3
import hashlib
import subprocess
from pathlib import Path

checks = [
    ("mini-swe-agent", "dfe32190c73ffa8efa5dcc1346bbb5d52ad0fa77",
     "src/minisweagent/config/benchmarks/swebench.yaml",
     Path("artifacts/MSWE-001/NEW/swebench.yaml")),
    ("mini-swe-agent", "56613dd4549087b12fc57c193de2cec1ca1b688f",
     "src/minisweagent/config/benchmarks/swebench.yaml",
     Path("artifacts/MSWE-001/OLD/swebench.yaml")),
    ("gemini-cli", "764b195977f453bd8b625a3223a64b5d4f2e50f2",
     "packages/core/src/core/prompts.ts",
     Path("artifacts/GEMINI-15728/NEW/prompts.ts")),
    ("gemini-cli", "16b35910e2b919b249199fdefc4adff629b12705",
     "packages/core/src/skills/builtin/skill-creator/SKILL.md",
     Path("artifacts/GEMINI-16394/NEW/SKILL.md")),
    ("gaia", "733822e282bc80d1b3567b2bc25d4928eba74461",
     "hub/agents/email/python/gaia_agent_email/agent.py",
     Path("artifacts/GAIA-01/OLD/agent.py")),
    ("zed", "ab017129d8646b09c29f1fa9ef3d07b318f68005",
     "crates/assistant_tools/src/templates/edit_file_prompt.hbs",
     Path("artifacts/ZED-01/NEW/edit_file_prompt.hbs")),
]
ok = True
for repo, commit, path, local in checks:
    p = subprocess.run(
        ["git", "-C", f"_work/repos/{repo}", "show", f"{commit}:{path}"],
        capture_output=True,
    )
    git_h = hashlib.sha256(p.stdout).hexdigest()
    loc_h = hashlib.sha256(local.read_bytes()).hexdigest()
    match = git_h == loc_h and p.returncode == 0
    print(f"{'OK' if match else 'FAIL'} {local} git={git_h[:12]} file={loc_h[:12]} rc={p.returncode}")
    ok = ok and match
print("all_ok" if ok else "FAILED")
