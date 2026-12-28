"""A wording screen for reports of choices made in another channel."""

import re
from collections import Counter

if __package__:
    from .citation_frame import PAPER as P
    from .citation_frame import YEAR_START, histories, sha
    from .portfolios import read
else:
    from citation_frame import PAPER as P
    from citation_frame import YEAR_START, histories, sha
    from portfolios import read


WORDS = (
    r"slack|discord|zulip|gitter|irc|hipchat|mattermost|telegram|whatsapp|signal group|skype|zoom|hangouts?|matrix\.(?:to|org)|matrix (?:chat|room|channel)|discourse|google (?:meet|chat|groups)|(?:teams|group|video|voice|private|team|dev|developer|maintainer|community) (?:channel|calls?|meetings?|chats?|conference)|chat rooms?|chatrooms?|mailing[- ]lists?|mailinglist|listserv",
    r"e-?mails?|e-?mailed|off[- ]?line|off[- ]?list|in[- ]person|stand[- ]?ups?|meetings?|meetups?|dms?|dm['’]?d|(?:private|direct) (?:messages?|conversation|discussion)|(?:on|in|over|during|after|from) (?:a |the |our |that |yesterday.s |today.s |last |this |an? earlier |this week.s )?(?:call|chat|sync|conference|videoconference|conference call|video call)|chats?|chatted|privately|side[- ]?channel",
    r"as (?:we |already |previously |just |was |has been )?(?:discussed|agreed|mentioned|decided|requested)|(?:we |previously |already |just |have |briefly |after |i )(?:discussed|talked|agreed|spoke|chatted)|(?:discussed|talked|spoke|chatted|conversation|discussion|agreement|decided|agreed|talking|chatting|discussing) (?:with|in|on|at|via|over|to|during|elsewhere)|(?:our|earlier|another|separate|previous|verbal|offline|after|per) (?:conversation|discussion|agreement|decision|talk)|(?:spoke|talked|talking|speaking) to|we (?:had|have had) (?:an? |some )?(?:conversation|discussion|talk)",
)
HITS = tuple(re.compile(r"\b(?:" + x.replace(" ", r"\s+") + r")\b", re.I) for x in WORDS)
SOURCES = ("conversation", "git")
ROUNDS = ("channels", "channels-again")


def locate(text):
    return sorted([m.start(), m.end(), n] for n, r in enumerate(HITS) for m in r.finditer(text))


def isolated(matches, length):
    if not matches:
        return [[0, min(length, 1000)]]
    out = []
    for i, j, _ in matches:
        left, right = max(0, i - 500), min(length, j + 600)
        if out and left <= out[-1][1]:
            out[-1][1] = max(out[-1][1], right)
        else:
            out.append([left, right])
    return out


def population():
    events = read(P / "intent-frame.jsonl")
    assert len(events) == 33434
    for e in events:
        yield dict(
            source="conversation",
            event=e["event"],
            time=e["at"],
            unit=e["task"],
            project=e["task"].rsplit("-", 1)[0].replace("__", "/"),
            url=e["url"],
            kind=e["kind"],
            lines=e["lines"],
            sha=e["scrubbed"],
        )
    for h in histories():
        name = h["project"]
        for pos, (rev, when, *_) in enumerate(h["events"]):
            if when >= YEAR_START:
                yield dict(
                    source="git",
                    event=pos,
                    time=when,
                    project=name,
                    unit=rev,
                    url=f"https://github.com/{name}/commit/{rev}",
                    kind="commit",
                )


def order(seq, tag):
    return sorted(seq, key=lambda r: sha(tag + "|" + r["url"]))


def select(rows):
    group = []
    for source in SOURCES:
        pool = [r for r in rows if r["source"] == source]
        group += order((r for r in pool if r["matches"]), "channel-hit")[:3072]
        group += order((r for r in pool if not r["matches"]), "channel-quiet")[:256]
    return order(group, "channel-first")


def repeat(rows):
    return order(
        [r for r in rows if r["grade"] != "N"]
        + order((r for r in rows if r["grade"] == "N"), "channel-negative")[:128],
        "channel-repeat",
    )


def check():
    assert locate("As we discussed on Slack, use the small form.")
    assert locate("Updated during our meeting")[0][2] == 1
    assert not locate("The picker selected the meetinghouse.")
    assert isolated(locate("mailing list"), 12) == [[0, 12]]
    allrows = list(population())
    assert len(allrows) == len({r["url"] for r in allrows})
    count = Counter(r["source"] for r in allrows)
    assert count == dict(git=117716, conversation=33434)
    print("Population", dict(count))


if __name__ == "__main__":
    check()
