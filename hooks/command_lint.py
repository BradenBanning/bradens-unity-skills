"""PostToolUse hook for Bash and PowerShell commands inside a Unity project: rules that only warn.

- unity-cli.script-eval: `unity command script eval` (or unity-eval.sh) ran. Prefer a custom CLI command or a
  reusable script under Tools/.
- git.main-branch: a commit landed directly on main or master. Use short-lived feature branches off main.
"""

import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard_common as gc  # noqa: E402

COMMAND_TOOLS = {"Bash", "PowerShell"}
GIT_TIMEOUT_SECONDS = 10
MAIN_BRANCHES = {"main", "master"}
SCRIPT_EVAL = re.compile(
    r"(?:^|[;&|(\n]|\b(?:then|do|exec)\b)\s*(?:&\s*)?[\"']?(?:[\w:.~-]*[\\/])*unity(\.exe)?[\"']?\s+command\s+script"
    r"\s+eval\b|(?:^|[;&|\n]|\bbash\s+)\s*[\"']?(?:[\w:.~-]*[\\/])*unity-eval\.sh"
)
GIT_COMMIT = re.compile(r"(?<![\w-])git(\.exe)?(\s+-[Cc]\s+(\"[^\"]*\"|'[^']*'|\S+))*\s+commit\b")


def current_branch(repo_dir):
    try:
        result = subprocess.run(
            ["git", "-C", repo_dir, "branch", "--show-current"],
            capture_output=True,
            timeout=GIT_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.decode().strip() if result.returncode == 0 else None


def main():
    event = gc.read_event()
    if not event or event.get("tool_name") not in COMMAND_TOOLS:
        return
    command = (event.get("tool_input") or {}).get("command") or ""
    cwd = event.get("cwd") or os.getcwd()
    findings = gc.Findings()
    script_eval = SCRIPT_EVAL.search(command)
    if script_eval:
        ctx = gc.Context(gc.directory_at(command, cwd, script_eval.start()))
        if ctx.unity_enabled("unity-cli.script-eval"):
            findings.add(
                "unity-cli.script-eval",
                "That used script eval. For anything you'll run again, write a custom `unity command` (or a debug "
                "menu control) or a reusable script under Tools/ instead of one-off evals.",
            )
    commit = GIT_COMMIT.search(command)
    if commit:
        repo_dir = gc.git_directory(command, cwd, commit)
        ctx = gc.Context(repo_dir)
        branch = current_branch(repo_dir) if ctx.unity_enabled("git.main-branch") else None
        if branch in MAIN_BRANCHES:
            findings.add(
                "git.main-branch",
                f"That commit went straight to {branch}. This project uses short-lived feature branches off main; "
                "for the next change, create a branch first and merge main in before finishing.",
            )
    if findings:
        gc.warn(findings)


if __name__ == "__main__":
    main()
