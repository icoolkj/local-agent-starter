from pathlib import Path
import re

def confined_path(root: Path, relative: str) -> Path:
    if not isinstance(relative,str) or not relative or '\x00' in relative:
        raise ValueError('path must be a non-empty relative path')
    # Normalise the root first: on macOS /var is a symlink to /private/var, so
    # comparing a resolved child against an unresolved root wrongly reports
    # "outside the allowed workspace" (breaks every write under /var/folders).
    root=Path(root).resolve()
    p=(root/relative).resolve()
    if p != root and root not in p.parents:
        raise ValueError('path is outside the allowed workspace')
    return p

# ---- shell guard (for the opt-in run_shell tool only) ----
# Design: single simple command, no chaining / redirection / substitution,
# first token must be on the allowlist, and any denylist pattern rejects.
SHELL_DENY = (
    r'\bsudo\b', r'\brm\b', r'\bmkfs\b', r'\bdd\b', r'\bkill\b', r'\bpkill\b',
    r'\bshutdown\b', r'\breboot\b', r'\bchmod\b', r'\bchown\b', r'\bcurl\b.*\|\s*sh',
    r'\bwget\b.*\|\s*sh', r'\bnc\b', r'\bssh\b', r'\bscp\b',
)
SHELL_CHAIN = (';', '&&', '||', '|', '>', '<', '$(', '`', '\n', '\r')
SHELL_ALLOW = {
    'ls', 'pwd', 'echo', 'cat', 'head', 'tail', 'wc', 'grep', 'find', 'file',
    'stat', 'diff', 'sort', 'uniq', 'date', 'du', 'df', 'which', 'python3',
    'pip', 'git', 'ffmpeg', 'ffprobe', 'tree',
}
# git subcommands that are read-only enough for the local agent
GIT_ALLOW = {'status', 'log', 'diff', 'show', 'branch', 'rev-parse'}

def check_shell_command(command: str) -> None:
    if not isinstance(command, str) or not command.strip():
        raise ValueError('command must be a non-empty string')
    if len(command) > 1000:
        raise ValueError('command too long')
    for token in SHELL_CHAIN:
        if token in command:
            raise ValueError(f'shell metacharacter not allowed: {token!r}')
    for pattern in SHELL_DENY:
        if re.search(pattern, command):
            raise ValueError(f'command blocked by denylist: {pattern}')
    parts = command.strip().split()
    if parts[0] not in SHELL_ALLOW:
        raise ValueError(f'command not on allowlist: {parts[0]}')
    if parts[0] == 'git' and (len(parts) < 2 or parts[1] not in GIT_ALLOW):
        raise ValueError('only read-only git subcommands are allowed (status/log/diff/show/branch/rev-parse)')
    if parts[0] == 'pip' and parts[1:2] != ['list']:
        raise ValueError('pip is list-only in the local agent')

# Paths the write tool must never touch, even inside the workspace.
WRITE_DENY_SUFFIXES = ('.env', '.key', '.pem', '.p12', '.pfx')
WRITE_DENY_NAMES = {'.env', 'credentials.json', 'secrets.json'}

def check_write_path(p: Path) -> None:
    name = p.name
    if name in WRITE_DENY_NAMES or any(name.endswith(s) for s in WRITE_DENY_SUFFIXES):
        raise ValueError(f'writing to {name} is not allowed')
