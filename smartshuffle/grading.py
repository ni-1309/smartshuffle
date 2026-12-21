"""Tính điểm theo quy chế thi tốt nghiệp THPT 2025."""
from __future__ import annotations

from .structure import MCQ, TF, SHORT, SubjectStructure, tf_score


def _num(s: str):
    try:
        return float(s.replace(",", "."))
    except (ValueError, AttributeError):
        return None


def short_equal(got: str, want: str) -> bool:
    if not got or got == "X" or not want:
        return False
    g, w = got.replace(".", ","), want.replace(".", ",")
    if g == w:
        return True
    a, b = _num(g), _num(w)
    return a is not None and b is not None and abs(a - b) < 1e-9


def score(answers: dict, key: dict, subject: SubjectStructure) -> dict:
    """answers: {'p1': [...], 'p2': [[...]], 'p3': [...]}; key: Version.key()."""
    k1, k2, k3 = key.get(MCQ, []), key.get(TF, []), key.get(SHORT, [])
    p1_ok = [answers["p1"][i] == a if i < len(answers["p1"]) else False for i, a in enumerate(k1)]
    s1 = sum(p1_ok) * subject.mcq_point

    p2_counts = []
    for i, s in enumerate(k2):
        got = answers["p2"][i] if i < len(answers["p2"]) else []
        p2_counts.append(sum(1 for j, ch in enumerate(s) if j < len(got) and got[j] == ch))
    s2 = sum(tf_score(c) for c in p2_counts)

    p3_ok = [short_equal(answers["p3"][i] if i < len(answers["p3"]) else "", a) for i, a in enumerate(k3)]
    s3 = sum(p3_ok) * subject.short_point

    total = round(s1 + s2 + s3, 2)
    return {
        "p1_ok": p1_ok, "p2_counts": p2_counts, "p3_ok": p3_ok,
        "score_p1": round(s1, 2), "score_p2": round(s2, 2), "score_p3": round(s3, 2),
        "total": total,
        "n_p1_correct": sum(p1_ok), "n_p3_correct": sum(p3_ok),
    }
