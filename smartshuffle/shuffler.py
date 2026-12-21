"""Xáo đề: hoán vị thứ tự câu hỏi, phương án, ý Đúng/Sai."""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from .parser import Bank, Question
from .structure import MCQ, TF, SHORT, SubjectStructure


@dataclass
class ShuffleOptions:
    n_versions: int = 4
    start_code: int = 101
    random_codes: bool = False
    shuffle_questions: bool = True
    shuffle_choices: bool = True
    shuffle_statements: bool = False
    balance_answers: bool = True       # cân bằng số đáp án A/B/C/D trong mỗi đề
    pick_from_bank: bool = False       # rút ngẫu nhiên đúng số câu theo cấu trúc
    include_original: bool = False     # thêm "đề gốc" (mã 000) không xáo
    seed: int | None = None


@dataclass
class VItem:
    uid: str
    qtype: str
    perm: list[int]            # perm[vị trí mới] = chỉ số gốc
    answer: object             # đáp án theo thứ tự mới
    number: int = 0            # số thứ tự câu trong phần


@dataclass
class Version:
    code: str
    parts: dict[str, list[VItem]] = field(default_factory=dict)

    def key(self) -> dict:
        return {
            MCQ: ["ABCD"[it.answer] if it.answer is not None else "" for it in self.parts.get(MCQ, [])],
            TF: ["".join("Đ" if x else "S" for x in it.answer) for it in self.parts.get(TF, [])],
            SHORT: [it.answer or "" for it in self.parts.get(SHORT, [])],
        }

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "parts": {t: [vars(it) for it in items] for t, items in self.parts.items()},
            "key": self.key(),
        }

    @staticmethod
    def from_dict(d: dict) -> "Version":
        v = Version(d["code"])
        v.parts = {t: [VItem(**it) for it in items] for t, items in d["parts"].items()}
        return v


def _units(questions: list[Question]) -> list[list[Question]]:
    units: list[list[Question]] = []
    seen: dict[int, list[Question]] = {}
    for q in questions:
        if q.group is None:
            units.append([q])
        elif q.group in seen:
            seen[q.group].append(q)
        else:
            seen[q.group] = [q]
            units.append(seen[q.group])
    return units


def _pick(units: list[list[Question]], need: int, rng: random.Random) -> list[list[Question]]:
    pool = units[:]
    rng.shuffle(pool)
    chosen, total = [], 0
    for u in pool:
        if total + len(u) <= need:
            chosen.append(u)
            total += len(u)
        if total == need:
            break
    # giữ thứ tự gốc của các câu được chọn
    order = {id(u): i for i, u in enumerate(units)}
    chosen.sort(key=lambda u: order[id(u)])
    return chosen


def make_codes(opts: ShuffleOptions, rng: random.Random) -> list[str]:
    if opts.random_codes:
        codes = rng.sample(range(101, 1000), opts.n_versions)
        return [f"{c:03d}" for c in codes]
    return [f"{opts.start_code + i:03d}" for i in range(opts.n_versions)]


def shuffle(bank: Bank, subject: SubjectStructure, opts: ShuffleOptions) -> list[Version]:
    rng = random.Random(opts.seed)
    need = {MCQ: subject.n_mcq, TF: subject.n_tf, SHORT: subject.n_short}
    versions: list[Version] = []
    codes = make_codes(opts, rng)
    if opts.include_original:
        codes = ["000"] + codes

    for code in codes:
        original = code == "000"
        v = Version(code)
        for qtype in (MCQ, TF, SHORT):
            qs = bank.by_type(qtype)
            if not qs:
                continue
            units = _units(qs)
            if opts.pick_from_bank and subject.code != "custom" and need[qtype] and len(qs) > need[qtype]:
                units = _pick(units, need[qtype], rng)
            if opts.shuffle_questions and not original:
                rng.shuffle(units)
            items: list[VItem] = []
            counter = {i: 0 for i in range(4)}
            for unit in units:
                for q in unit:
                    items.append(_shuffle_item(q, opts, rng, counter, original))
            for i, it in enumerate(items, 1):
                it.number = i
            v.parts[qtype] = items
        versions.append(v)
    return versions


def _shuffle_item(q: Question, opts: ShuffleOptions, rng: random.Random,
                  counter: dict[int, int], original: bool) -> VItem:
    if q.qtype == MCQ:
        n = len(q.choices)
        perm = list(range(n))
        if opts.shuffle_choices and not q.fixed_choices and not original and n > 1:
            if opts.balance_answers and q.answer is not None and n == 4:
                least = min(counter.values())
                target = rng.choice([k for k, c in counter.items() if c == least])
                others = [i for i in range(n) if i != q.answer]
                rng.shuffle(others)
                perm = others[:target] + [q.answer] + others[target:]
            else:
                rng.shuffle(perm)
        ans = perm.index(q.answer) if q.answer is not None and q.answer in perm else None
        if ans is not None and ans in counter:
            counter[ans] += 1
        return VItem(q.uid, MCQ, perm, ans)
    if q.qtype == TF:
        n = len(q.statements)
        perm = list(range(n))
        if opts.shuffle_statements and not original:
            rng.shuffle(perm)
        ans = [bool(q.answer[i]) if i < len(q.answer) else False for i in perm]
        return VItem(q.uid, TF, perm, ans)
    return VItem(q.uid, SHORT, [], q.answer)
