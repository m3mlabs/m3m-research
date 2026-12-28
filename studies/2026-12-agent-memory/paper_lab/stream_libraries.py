"""Verify the contemporaneous public library sources used in the stream case."""

import json
from pathlib import Path

from field_lab.history import digest
from review.citation_frame import PAPER

from .projected_review import blobid
from .score import lines


def collect():
    checks = [
        [(385, 389, "~IOBase.close"), (808, 814, "underlying binary buffer")],
        [
            (406, 419, "self.close()"),
            (2170, 2175, "self.buffer.close()"),
            (2415, 2421, "self._buffer = None"),
        ],
        [
            (1389, 1391, "_PyIOBase_finalize"),
            (1480, 1492, "self->buffer = NULL"),
            (2991, 3026, "self->buffer, &PyId_close"),
        ],
        [(279, 285, "_PyIO_str_close")],
        [(74, 80, "wrapper.should_wrap()", "return stream")],
        [
            (25, 29, "self.__convertor = converter", "getattr(self.__wrapped"),
            (80, 81, "StreamWrapper(wrapped, self)"),
            (106, 114, "self.convert or self.strip or self.autoreset"),
        ],
    ]
    root = Path("../backrefs/python")
    results = []
    for i, required in enumerate(checks):
        doc = json.loads(
            "".join(p.read_text().removesuffix("\n") for p in sorted(root.glob(f"{i}-*.part")))
        )
        raw = doc["content"].encode()
        assert blobid(raw) == doc["sha"] and doc["ref"] == ("v3.8.0" if i < 4 else "0.4.3")
        pins = {}
        if i >= 4:
            for env in ("stream38-yes", "stream-yes"):
                (src,) = Path("..", env, "lib").glob("python*/site-packages/" + doc["path"])
                assert src.read_bytes() == raw
                pins[env] = digest(raw)
        cut = []
        for start, end, *terms in required:
            body = "\n".join(doc["content"].splitlines()[start - 1 : end])
            assert all(q in body for q in terms)
            cut.append(dict(first=start, last=end, sha256=digest(body.encode())))
        results.append(
            dict(url=doc["display_url"], blob=doc["sha"], sha256=digest(raw), wheel=pins, spans=cut)
        )
    lines(PAPER / "black-libraries.jsonl", results)


if __name__ == "__main__":
    collect()
