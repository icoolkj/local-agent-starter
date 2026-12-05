"""Opt-in extra tools. Disabled unless AGENT_ENABLE_EXTRA_TOOLS=1.

These are the tools that move the starter from "read-only" toward a
Muse/Manus-like local agent: run a shell command, write a file, fetch a URL.
Each one is confined, audited, and deliberately narrow. See
docs/EXTENSIONS.md for the risk notes and the approval policy that must
apply before any irreversible action (send, delete, buy, publish).
"""
import shlex
import socket
import subprocess
import urllib.error
import urllib.parse
import urllib.request

from .security import check_shell_command, check_write_path, confined_path

MAX_SHELL_OUTPUT = 10_000
MAX_WRITE_BYTES = 1_000_000
MAX_FETCH_BYTES = 200_000


def extra_schemas():
    return [
        {'type': 'function', 'function': {
            'name': 'run_shell',
            'description': 'Run one allowlisted, read-only shell command inside the workspace. No chaining, pipes, redirection, or substitution.',
            'parameters': {'type': 'object', 'properties': {
                'command': {'type': 'string', 'description': 'Single simple command, e.g. "ls -la" or "git status"'},
                'timeout': {'type': 'integer', 'description': 'Seconds before the command is killed (default 30, max 120)'}},
            'required': ['command']}}},
        {'type': 'function', 'function': {
            'name': 'write_workspace_text',
            'description': 'Write UTF-8 text to a file inside the allowed workspace only. Never writes .env or credential files.',
            'parameters': {'type': 'object', 'properties': {
                'path': {'type': 'string', 'description': 'Relative file path inside the workspace'},
                'content': {'type': 'string', 'description': 'Full file content to write'}},
            'required': ['path', 'content']}}},
        {'type': 'function', 'function': {
            'name': 'web_fetch',
            'description': 'Fetch a public http(s) URL as text. No credentials, no private-network hosts.',
            'parameters': {'type': 'object', 'properties': {
                'url': {'type': 'string', 'description': 'Public http(s) URL to fetch'}},
            'required': ['url']}}},
    ]


def _is_private_host(host: str) -> bool:
    host = (host or '').lower().rstrip('.')
    if host in ('localhost',) or host.endswith('.local'):
        return True
    if host.startswith(('127.', '10.', '192.168.')):
        return True
    if host.startswith('172.'):
        try:
            second = int(host.split('.')[1])
            if 16 <= second <= 31:
                return True
        except (IndexError, ValueError):
            pass
    if host in ('::1', '[::1]'):
        return True
    return False


def dispatch_extra(name, args, cfg):
    if name == 'run_shell':
        command = args.get('command', '')
        check_shell_command(command)
        timeout = args.get('timeout') or 30
        timeout = max(1, min(int(timeout), 120))
        proc = subprocess.run(
            shlex.split(command), cwd=str(cfg['workspace']),
            capture_output=True, text=True, timeout=timeout)
        out = (proc.stdout + proc.stderr)[:MAX_SHELL_OUTPUT]
        return f'exit={proc.returncode}\n{out}'
    if name == 'write_workspace_text':
        p = confined_path(cfg['workspace'], args.get('path', ''))
        check_write_path(p)
        content = args.get('content', '')
        if len(content.encode('utf-8')) > MAX_WRITE_BYTES:
            raise ValueError('content exceeds 1 MB write limit')
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')
        return f'wrote {p.stat().st_size} bytes to {p.name}'
    if name == 'web_fetch':
        url = args.get('url', '')
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ('http', 'https') or not parsed.hostname:
            raise ValueError('only public http(s) URLs are allowed')
        if _is_private_host(parsed.hostname):
            raise ValueError('private-network hosts are not allowed')
        req = urllib.request.Request(url, headers={'User-Agent': 'local-agent-starter/0.2'})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                raw = r.read(MAX_FETCH_BYTES + 1)
        except urllib.error.HTTPError as e:
            raise ValueError(f'HTTP {e.code}') from e
        except (urllib.error.URLError, socket.timeout) as e:
            raise ValueError(f'fetch failed: {e}') from e
        if len(raw) > MAX_FETCH_BYTES:
            raise ValueError('response exceeds 200 KB fetch limit')
        return raw.decode('utf-8', errors='replace')
    raise ValueError('tool not allowed')
