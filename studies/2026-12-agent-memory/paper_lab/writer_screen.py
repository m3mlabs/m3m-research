"""Prepare the earlier release packets for text-only calls. Read no future case."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from review.pack import PRIVATE

from .packets import tag
from .prospective import TASK, P, read, request, schedule
from .score import lines

INDEX = P / "author-plan.jsonl"
HOLD = [
    re.compile(r"(?i)\b(?:exploit|vulnerab|xss\b|cve[-\s0-9])"),
    re.compile(
        r"(?:AKIA|ASIA)[0-9A-Z]{16}|-----BEGIN\s|(?:sk-proj-|sk-ant-|gh[pousr]_|github_pat_)[a-zA-Z0-9_-]{12}|eyJ[a-zA-Z0-9._-]{20}|xox[baprs]-|AIza[a-zA-Z0-9_-]{35}"
    ),
    re.compile(
        r"""(?i)\b\w*?(?:PASSW(?:OR)?D|SECRET|ACCESS_KEY|API_KEY|ACCESSKEY|TOKEN|SECRETKEY)\w*?["']?\s*[:=][ >]?\s*["']?[A-Za-z0-9_-]{12}"""
    ),
    re.compile(
        r"(?i)(?:[a-z0-9._+-]+:[^ \n/]{3,}@[A-Za-z0-9_.]+)|\b(?:\w*?PASSWORD|SECRET|PRIVATE[_-]KEY|API[_-]KEY)\s*[:=]\s*[^\n]{10,}"
    ),
    re.compile(
        r"(?i)ssh-(?:ed25519|rsa)|x-amz-|GITHUB_TOKEN|authorization:\s*\S+|password=|\.pem\b|bearer\s+(?!token)"
    ),
]

# Preserve public GitHub issue and review numbers. Discard query parameters,
# other links, addresses, local account names and long opaque identifiers.
LINK = re.compile(r"""(?i)(?:[a-z]{2,8}://|www\.)[^\s\]()<>"']+""")
PUBLIC = re.compile(
    r"(?i)^https://github\.com/[\w.-]+/[\w.-]+/(?:issues|pull)/\d+(?:#(?:issuecomment-|discussion_r|pullrequestreview-)\d+)?$"
)
ADDRESS = re.compile(
    r"(?i)[\w.+-]+@[\w.-]+\.[a-z]{2,}|/(?:Users|home)/[^/\s]+|/(?:private/)?var/folders/\S+|/private/tmp/\S+"
)
HANDLE = re.compile(r"(?<![\w/])@[a-zA-Z0-9][\w-]{1,38}\b")
OPAQUE = re.compile(
    r"(?<!\w)(?:\d{11,}|(?:\d{1,3}\.){3}\d{1,3}|[0-9a-fA-F-]{32,})(?!\w)|(?=[A-Za-z0-9_+=-]*\d)[A-Za-z0-9_+=-]{40,}"
)
TAGS = ("links", "addresses", "handles", "opaque")


def screen(text):
    for i, pattern in enumerate(HOLD):
        if pattern.search(text):
            return "", dict(hold=i + 1)
    counts = dict.fromkeys(TAGS, 0)

    def links(m):
        if PUBLIC.fullmatch(m[0]):
            return m[0]
        counts["links"] += 1
        return "[link]"

    body = LINK.sub(links, text)
    for key, pattern, label in zip(
        TAGS[1:], (ADDRESS, HANDLE, OPAQUE), ("address", "account", "id")
    ):
        if key == "handles":
            prefix, part, rest = body.partition("\n\nRegression test change\n")
            clean, counts[key] = pattern.subn("[" + label + "]", prefix)
            body = clean + part + rest
        else:
            body, counts[key] = pattern.subn("[" + label + "]", body)
    assert not PRIVATE.search(body)
    assert "\x00" not in body and "notifications/unsubscribe" not in body.lower()
    return body, counts


def packet(root, earlier, seq):
    key = earlier["id"]
    info = dict(id=key, slot=earlier["slot"], payload=earlier["payload"], task=tag(TASK))
    if not earlier["menu"]:
        return dict(**info, state="no_site"), None
    text = read(root / "predict", earlier)
    body, record = screen(text)
    if not body:
        return dict(**info, state="withheld", **record), None
    for j, index in enumerate(earlier["menu"], 1):
        assert f"\n\nSite {j}  " + earlier["spans"][index] + "\n" in body, key
    msg = request(body)
    signature = tag(json.dumps(msg, separators=(",", ":")))
    return dict(
        **info, state="enrolled", seq=seq, request=signature, body=tag(body), changes=record
    ), msg


def materials(root):
    seq = 0
    for w in schedule():
        row, msg = packet(root, w, seq + 1)
        if msg:
            seq += 1
        yield row, msg


def frozen(root):
    assigned = [json.loads(t) for t in INDEX.read_text().splitlines()]
    for (record, message), expected in zip(materials(root), assigned, strict=True):
        assert record == expected
        if message:
            yield record, message


def check():
    assert (
        screen("message at https://example.invalid/index?format=signed")[0] == "message at [link]"
    )
    assert (
        screen("Test user@example.invalid /home/fake/project @handle")[0]
        == "Test [address] [address]/project [account]"
    )
    assert screen("Check token = abc123def456")[0] == ""
    assert screen("2018-01-01\nhttps://github.com/example/example/issues/143")[1]["links"] == 0


if __name__ == "__main__":
    pa = argparse.ArgumentParser()
    pa.add_argument("--root", type=Path, default=Path(".."))
    pa.add_argument("--seal", action="store_true")
    args = pa.parse_args()
    check()
    rows = [r for r, _ in materials(args.root)]
    print("Release schedule", Counter(r["state"] for r in rows))
    print("Preflight exclusions", Counter(r["hold"] for r in rows if "hold" in r))
    print("Changed inputs", sum(r["payload"] != r["body"] for r in rows if "body" in r))
    print("Replacements", {k: sum(r.get("changes", {}).get(k, 0) for r in rows) for k in TAGS})
    if args.seal:
        lines(INDEX, rows)
        print("Validated requests", len(list(frozen(args.root))))
