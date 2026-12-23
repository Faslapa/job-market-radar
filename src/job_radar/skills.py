"""Find skills (and the required German level) in job ad text, using skills.yaml."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

SKILLS_FILE = Path(__file__).with_name("skills.yaml")


@dataclass(frozen=True)
class Skill:
    name: str
    category: str
    regex: re.Pattern
    implies: tuple[str, ...] = ()


def load_skills(path: Path = SKILLS_FILE) -> tuple[Skill, ...]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    skills = []
    for category, items in data.items():
        for item in items:
            flags = 0 if item.get("case_sensitive") else re.IGNORECASE
            pattern = "|".join(item["patterns"])
            # whole words only: "scalable" must not match Scala
            regex = re.compile(rf"(?<!\w)(?:{pattern})(?!\w)", flags)
            skills.append(Skill(item["name"], category, regex, tuple(item.get("implies", []))))

    names = [s.name for s in skills]
    duplicates = {n for n in names if names.count(n) > 1}
    if duplicates:
        raise ValueError(f"duplicate skills: {duplicates}")
    for s in skills:
        unknown = set(s.implies) - set(names)
        if unknown:
            raise ValueError(f"{s.name} implies unknown skills: {unknown}")
    return tuple(skills)


@lru_cache(maxsize=1)
def default_skills() -> tuple[Skill, ...]:
    return load_skills()


def clean_text(text: str) -> str:
    """Job descriptions often come as HTML. Strip tags and entities."""
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", html.unescape(text))


def extract_skills(text: str, skills: tuple[Skill, ...] | None = None) -> set[str]:
    skills = skills or default_skills()
    text = clean_text(text)
    by_name = {s.name: s for s in skills}

    found = {s.name for s in skills if s.regex.search(text)}
    todo = list(found)
    while todo:
        for implied in by_name[todo.pop()].implies:
            if implied not in found:
                found.add(implied)
                todo.append(implied)
    return found


CEFR = ["A1", "A2", "B1", "B2", "C1", "C2"]
_LEVEL_WORDS = [  # checked in this order, highest first ("very good" before "good")
    (r"native|mother tongue|muttersprach\w*", "C2"),
    (r"fluent|fließend\w*|verhandlungssicher\w*|excellent|hervorragend\w*|exzellent\w*", "C1"),
    (r"very good|sehr gut\w*|strong|proficient", "B2"),
    (r"good|gut\w*", "B1"),
    (r"basic|grundkenntnisse|grundlegend\w*", "A2"),
]


def german_level(text: str, skills: tuple[Skill, ...] | None = None) -> str | None:
    """Best guess of the German level a job asks for, e.g. "C1". None if German isn't mentioned."""
    skills = skills or default_skills()
    text = clean_text(text)
    german = next(s for s in skills if s.name == "German")

    best = None
    for match in german.regex.finditer(text):
        # the mention itself + a bit after it, but not into the English requirement
        after = re.split(r"(?i)englis(?:h|ch)", text[match.end() : match.end() + 30], maxsplit=1)[0]
        window = match.group(0) + after
        codes = re.findall(r"(?<!\w)([ABC][12])(?!\w)", window, re.IGNORECASE)
        if codes:
            level = max((c.upper() for c in codes), key=CEFR.index)
        else:
            level = next(
                (lvl for words, lvl in _LEVEL_WORDS if re.search(rf"(?<!\w)(?:{words})", window, re.I)),
                "B1",  # mentioned without a level
            )
        if best is None or CEFR.index(level) > CEFR.index(best):
            best = level
    return best
