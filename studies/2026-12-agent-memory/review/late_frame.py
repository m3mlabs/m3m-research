"""Review-time summarization of one candidate. The prompt has no link to the target."""

if __package__:
    from .slate_design import AUTHOR, author, signature
    from .slate_orders import digest, schedules
    from .verify import records
else:
    from slate_design import AUTHOR, author, signature
    from slate_orders import digest, schedules
    from verify import records

PREFIX = "You are recording one change at integration time for future code reviewers."
assert AUTHOR.startswith(PREFIX)
INSTRUCTION = (
    "You are summarizing an earlier change for someone reviewing a new patch."
    " Focus on what matters to the supplied patch, keeping new material separate from earlier facts."
    + AUTHOR[len(PREFIX) :]
)


def request(project, item, patch):
    old = author(project, item)
    return [
        dict(role="system", content=INSTRUCTION),
        dict(role="user", content=old[1]["content"] + "\n\nPatch under review\n" + patch),
    ]


def allocation(job, slot, index, base):
    rev = job["order"][slot]
    return dict(
        seq=job["seq"],
        slot=slot + 1,
        id=job["id"],
        head=rev,
        seed=base[rev]["seed"],
        previous=index[rev]["author"],
        query=index[job["id"]]["pieces"]["query"]["digest"],
        system=signature(INSTRUCTION),
    )


def views(job):
    return ["note0", "note1"] + (["repeat"] if job["repeat"] else [])


def frozen():
    queue, ix, earlier = schedules()
    plan = records("late-plan")
    assert len(plan) == 3030
    for task in queue:
        for j, rev in enumerate(task["order"]):
            q = plan[5 * (task["seq"] - 1) + j]
            assert all(q[k] == v for k, v in allocation(task, j, ix, earlier).items())
            assert q["previous"] != q["author"] and ix[rev]["input"] != q["input"]
            assert 0 < q["tokens"] <= 2304
            digest(q["author"])
            digest(q["input"])
    return queue, ix, earlier, plan
