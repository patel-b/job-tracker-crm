"""Outreach KPIs, calculated from interactions that have a Direction.

  out  = I reached out (email, call, voicemail, LinkedIn, text...)
  in   = they replied / reached out to me
  both = a meeting or call that actually happened (counts as a reply)

Interactions are grouped into threads: one per person (or per company when no person is set).
Walking a thread in date order, each run of "out" touches followed by an "in"/"both" is a
*sequence that got a reply*: the reply is credited to the last method used, and the sequence
records how many touches it took and in what order. Touches still waiting at the end are "no reply yet".
"""
from collections import Counter, defaultdict
from datetime import date
from statistics import median

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _d(s):
    try:
        return date.fromisoformat(s[:10])
    except (TypeError, ValueError):
        return None


def compute(conn):
    rows = conn.execute("""SELECT i.id, i.date, i.kind, i.direction, i.person_id, i.company_id
                           FROM interactions i WHERE i.direction IN ('out','in','both')
                             AND i.kind!='Imported' AND i.undone=0 AND i.deleted=0
                           ORDER BY i.date, i.id""").fetchall()
    threads = defaultdict(list)
    for r in rows:
        key = ("p", r["person_id"]) if r["person_id"] else ("c", r["company_id"])
        threads[key].append(r)

    out_by_channel, won_by_channel = Counter(), Counter()
    out_by_day, won_by_day_sent, replies_by_day = Counter(), Counter(), Counter()
    reached_touch, replied_at_touch = Counter(), Counter()
    seq_won, seq_open = Counter(), Counter()
    touches_needed, days_to_reply = [], []
    n_out = n_replies = n_open_threads = 0

    for events in threads.values():
        seq = []
        for e in events:
            d = _d(e["date"])
            if e["direction"] == "out":
                n_out += 1
                out_by_channel[e["kind"]] += 1
                if d:
                    out_by_day[DAYS[d.weekday()]] += 1
                seq.append(e)
            else:                                   # a reply or a meeting that happened
                n_replies += 1
                if d:
                    replies_by_day[DAYS[d.weekday()]] += 1
                if seq:
                    last = seq[-1]
                    won_by_channel[last["kind"]] += 1
                    ld = _d(last["date"])
                    if ld:
                        won_by_day_sent[DAYS[ld.weekday()]] += 1
                    for k in range(1, len(seq) + 1):
                        reached_touch[min(k, 5)] += 1
                    replied_at_touch[min(len(seq), 5)] += 1
                    touches_needed.append(len(seq))
                    seq_won[" → ".join(x["kind"] for x in seq)] += 1
                    fd = _d(seq[0]["date"])
                    if fd and d:
                        days_to_reply.append((d - fd).days)
                seq = []
        if seq:
            n_open_threads += 1
            for k in range(1, len(seq) + 1):
                reached_touch[min(k, 5)] += 1
            seq_open[" → ".join(x["kind"] for x in seq)] += 1

    def rate(a, b):
        return round(100 * a / b) if b else None

    channels = sorted(({"name": k, "sent": out_by_channel[k], "replies": won_by_channel[k],
                        "rate": rate(won_by_channel[k], out_by_channel[k])} for k in out_by_channel),
                      key=lambda x: (-(x["rate"] or 0), -x["sent"]))
    touches = [{"name": ("Touch %d" % k) if k < 5 else "Touch 5+", "reached": reached_touch[k],
                "replies": replied_at_touch[k], "rate": rate(replied_at_touch[k], reached_touch[k])}
               for k in range(1, 6) if reached_touch[k]]
    weekdays = [{"name": dname, "replies": replies_by_day[dname], "sent": out_by_day[dname],
                 "rate": rate(won_by_day_sent[dname], out_by_day[dname])} for dname in DAYS]
    sequences = [{"name": s, "won": n, "open": seq_open.get(s, 0)} for s, n in seq_won.most_common(8)]
    total_seqs = len(touches_needed) + n_open_threads
    return {
        "n_out": n_out, "n_replies": n_replies, "n_threads": len(threads),
        "reply_rate": rate(len(touches_needed), total_seqs),
        "avg_touches": round(sum(touches_needed) / len(touches_needed), 1) if touches_needed else None,
        "median_days": median(days_to_reply) if days_to_reply else None,
        "waiting": n_open_threads,
        "channels": channels, "touches": touches, "weekdays": weekdays, "sequences": sequences,
        "unlabelled": conn.execute("""SELECT COUNT(*) FROM interactions WHERE direction='' AND kind!='Imported'
                                      AND undone=0 AND deleted=0""").fetchone()[0],
    }
