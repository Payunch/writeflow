"""
Desktop CLI & Clipboard Integration for Grammarly Local.
Allows sovereign grammar checking anywhere in the OS via clipboard or terminal.
"""
import sys
import os
import subprocess
import argparse
from pathlib import Path

# Ensure package is on sys.path
root_dir = Path(__file__).resolve().parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from grammarly_local.engine import GrammarlyLocalEngine

def get_clipboard() -> str:
    """Read text from X11 clipboard or primary selection."""
    for cmd in [["xclip", "-selection", "clipboard", "-o"], ["xsel", "-b", "-o"]]:
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=2)
            if res.returncode == 0 and res.stdout:
                return res.stdout
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
    return ""

def set_clipboard(text: str) -> bool:
    """Copy text to X11 clipboard."""
    for cmd in [["xclip", "-selection", "clipboard"], ["xsel", "-b", "-i"]]:
        try:
            p = subprocess.Popen(cmd, stdin=subprocess.PIPE, text=True)
            p.communicate(input=text, timeout=2)
            if p.returncode == 0:
                return True
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
    return False

def send_notification(title: str, message: str):
    """Send desktop notification via notify-send."""
    try:
        subprocess.run(["notify-send", "-a", "Grammarly Local", "-i", "accessories-text-editor", title, message], timeout=2)
    except Exception:
        pass

def main():
    parser = argparse.ArgumentParser(description="Grammarly Local — Sovereign Desktop Grammar & Style Suite")
    parser.add_argument("text", nargs="?", default="", help="Text to check or fix")
    parser.add_argument("--clip", action="store_true", help="Process text from system clipboard and copy back fixed version")
    parser.add_argument("--fix", action="store_true", help="Output only the fully corrected text")
    parser.add_argument("--rewrite", choices=["formal", "casual", "concise", "confident"], help="Rewrite text to chosen style")
    parser.add_argument("--json", action="store_true", help="Output full JSON analysis")
    args = parser.parse_args()

    engine = GrammarlyLocalEngine.get_instance()

    target_text = args.text
    if args.clip:
        clip_content = get_clipboard()
        if not clip_content:
            print("  ⚠️ Clipboard is empty.")
            return
        target_text = clip_content

    if not target_text:
        print("Usage: python3 -m grammarly_local.desktop_bridge \"Your text here\" or --clip")
        return

    if args.rewrite:
        res = engine.rewrite(target_text, mode=args.rewrite)
        print(res["rewritten"])
        if args.clip:
            set_clipboard(res["rewritten"])
            send_notification("Grammarly Local: Rewritten", f"Rewritten to {args.rewrite.upper()} mode! Copied to clipboard.")
        return

    if args.fix or args.clip:
        fixed = engine.fix_all(target_text)
        if args.clip:
            set_clipboard(fixed)
            analysis = engine.check(target_text)
            send_notification(
                f"Grammarly Local (Score: {analysis['score']}/100)",
                f"Fixed {analysis['counts']['total']} issues! Ready to paste (Ctrl+V)."
            )
            print(f"✅ Text fixed and copied to clipboard! (Score: {analysis['score']}/100)")
        else:
            print(fixed)
        return

    # Default: Rich Terminal Analysis
    analysis = engine.check(target_text)
    if args.json:
        import json
        print(json.dumps(analysis, indent=2))
        return

    print("=" * 65)
    print(f" ✨ GRAMMARLY LOCAL SCORE: {analysis['score']} / 100")
    print("=" * 65)
    print(f" • Readability : {analysis['readability']['readability_label']} (Ease: {analysis['readability']['flesch_reading_ease']})")
    print(f" • Word Count  : {analysis['readability']['word_count']} words (~{analysis['readability']['reading_time_sec']}s read)")
    print(f" • Tone Detect : {analysis['tone']['formality']} | {analysis['tone']['confidence']}")
    print(f" • Issues Found: {analysis['counts']['total']} (🔴 {analysis['counts']['correctness']} Correctness | 🔵 {analysis['counts']['clarity']} Clarity | 🟢 {analysis['counts']['delivery']} Delivery)")
    print("-" * 65)

    if not analysis["issues"]:
        print(" 🎉 Excellent! No grammar, spelling, or clarity issues found.")
    else:
        for i, issue in enumerate(analysis["issues"], 1):
            cat = issue["category"]
            color_badge = "🔴" if cat == "Correctness" else ("🔵" if cat == "Clarity" else "🟢")
            orig = issue["original"]
            rep = issue["replacements"]
            rep_str = f" → {rep[0]}" if rep else ""
            print(f" {i:2d}. {color_badge} [{cat}: {issue['subcategory']}] '{orig}'{rep_str}")
            print(f"     💡 {issue['message']}")

    print("=" * 65)
    print(" 🛠️  AUTOMATICALLY FIXED VERSION:")
    print("=" * 65)
    print(engine.fix_all(target_text))
    print("=" * 65)

if __name__ == "__main__":
    main()