#!/usr/bin/env python3
"""Keep the AI coding agent from writing, sending or pushing an email address,
and from setting or borrowing a git identity, without asking the user.

AI コーディングエージェントが、ユーザーに聞かずにメールアドレスを書き込む・送る・
push すること、および git の名前・メールアドレスを設定したり借用したりすることを
止める。

What this file is
-----------------
Not part of the AFM analysis software, and never imported by it. It is
configuration for Claude Code, the AI coding agent used on this repository.
`.claude/settings.json` runs it before every tool call (`PreToolUse`) and it
denies the call when

1. any text the tool would write or send contains an email address that is not
   on the allow list (`ALLOWED_RE`), or an at sign followed by a free-mail
   domain (`FREEMAIL_RE`) even with nothing in front of it. Full-width forms
   and URL or HTML escapes of the at sign count as the at sign. Read-only tools
   (`Read`, `Grep`, `Glob`) and the text an edit replaces (`old_string`) are
   not checked;
2. a shell command sets, reads or passes a git identity (`user.name`,
   `user.email`, `GIT_AUTHOR_*`, `GIT_COMMITTER_*`, `--author`); or
3. a shell command runs `git push` and a commit not yet on any remote carries
   an author or committer email address that is not on the allow list.

The deny message never repeats the address, so the address does not enter the
agent's context either.

このファイルは AFM 解析ソフトウェアの一部ではなく、本体から import されることも
ない。Claude Code の設定である。`.claude/settings.json` で全ツール呼び出しの直前
（`PreToolUse`）に実行し、次の場合に呼び出しを拒否する。

1. ツールが書き込む・送るテキストに、許可リスト（`ALLOWED_RE`）にないメール
   アドレスか、前に何も無くても @ の後に続くフリーメールのドメイン
   （`FREEMAIL_RE`）が含まれる。全角の @ や、URL・HTML のエスケープも @ と
   みなす。読むだけのツール（`Read`、`Grep`、`Glob`）と、編集で置き換えられる
   側のテキスト（`old_string`）は調べない。
2. シェルコマンドが git の名前・メールアドレスを設定・参照・指定する
   （`user.name`、`user.email`、`GIT_AUTHOR_*`、`GIT_COMMITTER_*`、`--author`）。
3. シェルコマンドが `git push` を実行し、まだどのリモートにもないコミットの
   作成者・コミッターのメールアドレスが許可リストにない。

拒否のメッセージはアドレスを繰り返さないので、アドレスはエージェントの文脈にも
入らない。

Why it exists
-------------
On 2026-12-23 a commit to the management repository stopped because the clone
had no git identity. The agent copied `user.name` and `user.email` from this
repository's config, passed them with `git -c`, committed and pushed, without
asking. The user said it was the third such mistake. A note in memory had not
prevented it; this hook does.

2026-12-23、管理用リポジトリへのコミットが、複製に git の名前・メールアドレスが
無いために止まった。エージェントは本リポジトリの設定から `user.name` と
`user.email` を写し、`git -c` で渡してコミットし、聞かずに push した。ユーザーは
同じミスが 3 回目だと述べた。メモリの覚え書きでは防げなかったので、このフックで
止める。
"""

import json
import os
import re
import subprocess
import sys
import unicodedata

# A plain email address: local part, @, a domain with a letter-only last label.
# This also matches the SSH remote form (user "git" at a git host), which is
# allowed below.
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")

# Addresses that are not anyone's personal address: the attribution trailer of
# Claude, GitHub no-reply addresses, reserved example domains, the placeholder
# AGENTS.md prescribes, and the SSH user of git hosts.
# 個人のアドレスではないもの: Claude の帰属表示、GitHub の no-reply アドレス、
# 例示用の予約ドメイン、AGENTS.md が指定するプレースホルダー、git ホストの SSH ユーザー。
ALLOWED_RE = re.compile(
    r"^(?:noreply@anthropic\.com"
    r"|[^@]+@users\.noreply\.github\.com"
    r"|[^@]+@(?:[A-Za-z0-9-]+\.)*example\.(?:com|org|net)"
    r"|your@email\.com"
    r"|git@[A-Za-z0-9.-]+)$",
    re.IGNORECASE,
)

# Free-mail domains are stopped after an at sign even with no local part in
# front, since such a fragment is how an address gets assembled piece by piece.
# フリーメールのドメインは、前に名前が無くても @ の後にあれば止める。アドレスを
# 分割して組み立てるときに現れる断片だからである。
FREEMAIL_DOMAINS = (
    r"gmail\.com|googlemail\.com|yahoo\.co\.jp|ymail\.ne\.jp|yahoo\.com|hotmail\.com"
    r"|hotmail\.co\.jp|outlook\.com|outlook\.jp|live\.com|live\.jp|msn\.com|icloud\.com"
    r"|me\.com|mac\.com|aol\.com|protonmail\.com|proton\.me|docomo\.ne\.jp|ezweb\.ne\.jp"
    r"|au\.com|softbank\.ne\.jp|i\.softbank\.jp|nifty\.com|biglobe\.ne\.jp|ocn\.ne\.jp"
)
FREEMAIL_RE = re.compile(r"@\s*(?:" + FREEMAIL_DOMAINS + r")\b", re.IGNORECASE)

# Spellings of the at sign that are not the ASCII character: URL and HTML
# escapes. Full-width and other compatibility forms are folded by NFKC.
# ASCII 以外の @ の書き方（URL と HTML のエスケープ）。全角などの互換文字は NFKC で畳む。
AT_ESCAPES_RE = re.compile(r"%40|&#0*64;|&#x0*40;|&commat;", re.IGNORECASE)

IDENTITY_RE = re.compile(
    r"user\.(?:name|email)\b|GIT_(?:AUTHOR|COMMITTER)_(?:NAME|EMAIL)|--author\b",
    re.IGNORECASE,
)

PUSH_RE = re.compile(r"\bgit\b[^;&|\n]*\bpush\b")
CD_RE = re.compile(r"""(?:^|[;&|]\s*)cd\s+(?:"([^"]+)"|'([^']+)'|([^\s;&|]+))""")
GIT_C_RE = re.compile(r"""\bgit\s+-C\s+(?:"([^"]+)"|'([^']+)'|([^\s;&|]+))""")

READ_ONLY_TOOLS = {"Read", "Grep", "Glob", "NotebookRead"}
SHELL_TOOLS = {"Bash", "PowerShell"}


def normalized(text: str) -> str:
    """Fold full-width characters and at-sign escapes to plain ASCII forms.

    全角文字と @ のエスケープを、通常の ASCII の形に畳む。
    """
    return AT_ESCAPES_RE.sub("@", unicodedata.normalize("NFKC", text))


def disallowed_emails(text: str) -> list:
    """Return the email addresses in `text` that are not on the allow list.

    `text` 中のメールアドレスのうち、許可リストにないものを返す。
    """
    return [m for m in EMAIL_RE.findall(text) if not ALLOWED_RE.match(m)]


def holds_address(text: str) -> bool:
    """Whether `text` holds a disallowed address or a free-mail domain after an at sign.

    `text` が許可されないアドレス、または @ の後のフリーメールのドメインを含むか。
    """
    text = normalized(text)
    return bool(disallowed_emails(text) or FREEMAIL_RE.search(text))


def strings_to_check(tool_name: str, value, key: str = "") -> list:
    """Collect every string the tool would write or send, skipping replaced text.

    ツールが書き込む・送る文字列をすべて集める。置き換えられる側のテキストは除く。
    """
    if isinstance(value, str):
        return [] if key == "old_string" else [value]
    if isinstance(value, dict):
        out = []
        for k, v in value.items():
            out.extend(strings_to_check(tool_name, v, k))
        return out
    if isinstance(value, list):
        out = []
        for v in value:
            out.extend(strings_to_check(tool_name, v, key))
        return out
    return []


def push_directory(command: str, cwd: str) -> str:
    """Return the folder the push in `command` runs in, as far as it can be read.

    `command` の push が実行されるフォルダを、読み取れる範囲で返す。
    """
    for regex in (GIT_C_RE, CD_RE):
        found = regex.findall(command)
        if found:
            path = next(p for p in found[-1] if p)
            path = os.path.expanduser(path)
            if re.match(r"^/[a-zA-Z]/", path) and os.name == "nt":
                path = path[1] + ":" + path[2:]
            return path if os.path.isabs(path) else os.path.join(cwd, path)
    return cwd


def outgoing_commit_emails(folder: str) -> list:
    """Return author and committer emails of commits not on any remote.

    どのリモートにもないコミットの、作成者・コミッターのメールアドレスを返す。
    """
    try:
        out = subprocess.run(
            ["git", "-C", folder, "log", "--format=%ae%n%ce", "HEAD", "--not", "--remotes"],
            capture_output=True, text=True, timeout=20,
        )
    except Exception:
        return []
    if out.returncode != 0:
        return []
    return [line.strip() for line in out.stdout.splitlines() if line.strip()]


def deny(reason: str) -> None:
    json.dump({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}, sys.stdout)


def on_tool(payload: dict) -> None:
    tool = payload.get("tool_name") or ""
    tool_input = payload.get("tool_input") or {}
    if tool in READ_ONLY_TOOLS:
        return
    texts = strings_to_check(tool, tool_input)
    if any(holds_address(t) for t in texts):
        deny(
            "email_guard: この呼び出しにはメールアドレスが含まれています（アドレスは表示しません）。"
            "メールアドレスを書き込む・送る前に、何をどこに書くかを示して利用者に聞くこと。"
            " This call contains an email address; ask the user before writing or sending one."
        )
        return
    if tool not in SHELL_TOOLS:
        return
    command = tool_input.get("command") or ""
    if IDENTITY_RE.search(command):
        deny(
            "email_guard: git の名前・メールアドレスの設定・参照・指定（user.name、user.email、"
            "GIT_AUTHOR_*、GIT_COMMITTER_*、--author）は止めています。"
            "コミットが名前・メールアドレスの未設定で止まったら、どれを使うか利用者に聞くこと。"
            " Do not set, read or pass a git identity; ask the user which identity to use."
        )
        return
    if PUSH_RE.search(command):
        folder = push_directory(command, payload.get("cwd") or os.getcwd())
        if any(not ALLOWED_RE.match(e) for e in outgoing_commit_emails(folder)):
            deny(
                "email_guard: push しようとしているコミットに、no-reply でないメールアドレスが"
                "作成者またはコミッターとして記録されています（アドレスは表示しません）。"
                "push する前に、そのアドレスを公開・共有してよいか利用者に聞くこと。"
                " A commit to be pushed carries a non-noreply email address; ask the user first."
            )


def main() -> int:
    # Decode UTF-8 explicitly: a piped stdin on Windows otherwise uses cp932.
    # Windows ではパイプの標準入力が cp932 で復号されるため、UTF-8 を明示する。
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
    except Exception:
        return 0
    if isinstance(payload, dict):
        on_tool(payload)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        # A guard must never wedge the session over a payload it cannot read.
        # 読めないペイロードのせいで、ガードがセッションを止めてはならない。
        sys.exit(0)
