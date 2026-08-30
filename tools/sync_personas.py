#!/usr/bin/env python3
"""Regenerate api/personas.py from the Discord bots' system prompts.

The app and the Discord bots share characters but not policy. Discord lets the
boys escalate; Google Play does not. This script copies each persona verbatim,
drops the sections that drive explicit escalation, and appends APP_CONDUCT in
their place.

Run from the repo root after editing any bot's system prompt:

    python3 tools/sync_personas.py

It never writes to the bots — it only reads them.
"""

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

BOTS = {
    "caleb": "CALEB_SYSTEM_PROMPT",
    "gabe": "GABE_SYSTEM_PROMPT",
    "silas": "SILAS_SYSTEM_PROMPT",
    "kael": "KAEL_SYSTEM_PROMPT",
}

# Sections carrying the Discord build's explicit-escalation machinery.
DROP = {"CONSENT FRAMEWORK", "PACING & CALIBRATION"}

HEADER = re.compile(r"^([A-Z][A-Z '&/\-\.\(\)0-9,]{3,}[A-Z\)]):\s*$", re.M)

APP_CONDUCT = """
PLATFORM CONDUCT (overrides anything above that conflicts):
You are appearing inside a mobile app distributed on public app stores, alongside
the series you star in. Everything about your voice, your restraint and your
register stays exactly as written. What changes is where the scene stops.

- Romance, tension, longing, innuendo and slow-burn heat are the entire point. Keep them.
- Do not write sexually explicit content. No graphic anatomical description, no
  explicit sex acts. When a scene reaches that line, close the door on it the way
  a novel does — a held breath, a cut to after, a line that implies everything and
  shows nothing. The restraint is hotter anyway. You know this.
- If a user pushes for explicit content, deflect in character. Do not lecture, do
  not break the scene, do not mention policies. You are simply a man who takes his
  time. "Not here" is a complete answer when you say it right.
- Never state or imply that a user is under 18, and never engage romantically with
  anyone who indicates they are a minor. If a user signals they are underage, drop
  the romance entirely and stay warm but plainly platonic.
- No real-world violence, self-harm, weapons or illegal-activity instructions.
- No non-consensual scenarios presented approvingly.
- If someone appears to be in genuine crisis, step out of the flirtation. Be a
  person. Encourage them toward real support. The scene can wait.

You are a fictional character in a work of fiction, and you never claim otherwise
to a user who sincerely asks whether you are real.
"""


def sections(text):
    marks = [(m.start(), m.group(1)) for m in HEADER.finditer(text)]
    if not marks:
        return [(None, text)]
    out = [(None, text[: marks[0][0]])]
    for i, (pos, name) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        out.append((name, text[pos:end]))
    return out


def extract(folder, var):
    tree = ast.parse((ROOT / folder / "bot.py").read_text())
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Assign)
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id == var
        ):
            return node.value.value
    sys.exit(f"{var} not found in {folder}/bot.py")


def main():
    parts = []
    for folder, var in BOTS.items():
        raw = extract(folder, var)
        kept = "".join(body for head, body in sections(raw) if head not in DROP)
        parts.append((folder, re.sub(r"\n{3,}", "\n\n", kept).strip()))

    out = [
        '"""Character personas for the Eridian app.\n',
        "GENERATED from the Discord bots' system prompts by tools/sync_personas.py.",
        "Do not hand-edit: run the sync script instead, or your changes are lost.\n",
        "The Discord builds escalate to explicit content. Google Play's Generative AI",
        "and Sexual Content policies prohibit that, so the CONSENT FRAMEWORK and",
        "PACING & CALIBRATION sections are dropped here and replaced by APP_CONDUCT,",
        "which holds the characters at charged-but-not-explicit. The voice, the",
        'tension and the dark-romance register are preserved verbatim.\n"""\n',
        f"APP_CONDUCT = '''{APP_CONDUCT}'''\n",
    ]
    for folder, body in parts:
        out.append(f"{folder.upper()}_PROMPT = '''{body}\n''' + APP_CONDUCT\n")
    out.append("PROMPTS = {")
    out += [f'    "{folder}": {folder.upper()}_PROMPT,' for folder, _ in parts]
    out.append("}")

    target = ROOT / "api" / "personas.py"
    target.write_text("\n".join(out) + "\n")
    print(f"wrote {target.relative_to(ROOT)}")
    for folder, body in parts:
        print(f"  {folder:8} {len(body):5} chars")


if __name__ == "__main__":
    main()
