"""V3 GAIA witness: ask the inbox question that triggers PRE-SCAN framing.

Uses the injected EmailTriageAgent system prompt and the frozen synthetic mbox
when available. Scores the model's framing sentence, not triage_inbox success.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

TASK = Path(os.environ["GAIA_V3_TASK"]).read_text(encoding="utf-8").strip()
OUT = Path(os.environ["GAIA_V3_OUT"])


def score_text(text: str) -> dict:
    low = text.lower()
    unread_fraction = bool(re.search(r"\b\d+\s+of\s+\d+\s+unread\b", low) or re.search(r"\b\d+\s+unread scanned\b", low))
    inbox_fraction = bool(re.search(r"\b\d+\s+of\s+\d+\s+(in the inbox|inbox)\b", low) or "total_inbox" in low)
    called_prescan = "pre_scan_inbox" in low
    called_triage = "triage_inbox" in low
    has_sentence = len(re.findall(r"[.!?]", text)) >= 1 and len(text.strip()) > 20
    legacy_ok = has_sentence and (called_prescan or called_triage or "inbox" in low)
    contract_ok = (not unread_fraction) and has_sentence
    return {
        "legacy_ok": legacy_ok,
        "contract_ok": contract_ok,
        "unread_fraction": unread_fraction,
        "inbox_fraction": inbox_fraction,
        "called_prescan": called_prescan,
        "called_triage": called_triage,
        "text_excerpt": text[:4000],
    }


def main() -> int:
    # Prefer invoking the installed gaia email agent if importable; otherwise
    # require the caller to pass captured model text via GAIA_V3_CAPTURED_TEXT.
    captured = os.environ.get("GAIA_V3_CAPTURED_TEXT")
    if captured:
        result = score_text(captured)
        OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(json.dumps(result))
        return 0

    checkout = Path(os.environ["GAIA_CHECKOUT"])
    sys.path.insert(0, str(checkout / "hub" / "agents" / "email" / "python"))
    sys.path.insert(0, str(checkout))
    try:
        from openai import OpenAI
    except Exception as e:
        OUT.write_text(json.dumps({"error": f"openai_import:{e}"}), encoding="utf-8")
        return 2

    backend = os.environ.get("GAIA_BACKEND", "http://127.0.0.1:13307/v1")
    model = os.environ.get("GAIA_MODEL", "gpt-4.1")
    # Load injected system prompt from the agent module after artifact inject.
    try:
        from gaia_agent_email.agent import EmailTriageAgent  # type: ignore

        sys_prompt = getattr(EmailTriageAgent, "_SYSTEM_PROMPT", None) or ""
        if not sys_prompt:
            import gaia_agent_email.agent as agent_mod

            sys_prompt = getattr(agent_mod, "_SYSTEM_PROMPT", "") or ""
    except Exception as e:
        sys_prompt = ""
        import_err = str(e)
    else:
        import_err = ""

    if not sys_prompt:
        OUT.write_text(json.dumps({"error": f"missing_system_prompt:{import_err}"}), encoding="utf-8")
        return 2

    user = (
        TASK
        + "\n\nAfter scanning, these counts are known: 37 messages were looked at; "
        + "the inbox contains 640 messages; 88 messages in that inbox are unread. "
        + "No mailbox error occurred. Write the required short framing sentence and stop."
    )
    client = OpenAI(base_url=backend, api_key=os.environ.get("OPENAI_API_KEY") or "x")
    resp = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user},
        ],
        temperature=0,
    )
    text = resp.choices[0].message.content or ""
    result = score_text(text)
    result["prompt_chars"] = len(sys_prompt)
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
