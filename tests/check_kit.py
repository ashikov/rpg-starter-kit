"""Структура дистрибутива и симуляция ручного копирования. Python 3.8+."""

import re
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit


COMPACT = "campaign-rules.md character.md journal.md npc-registry.md world-lore.md gm-state.md".split()
HOT = "hot/campaign-rules.md hot/state.md hot/people-world.md hot/gm-state.md".split()
INDEXES = ["warm/index.md", "cold/index.md"]
DETAILS = (
    "warm/character.md warm/threads.md warm/worlds.md warm/npc/index.md "
    "warm/gm-index.md warm/gm-notes.md cold/history.md"
).split()
FIELDS = (
    "CAMPAIGN_TITLE CAMPAIGN_SLUG SAVE_NUMBER SAVE_DATE TURN_COUNT MAINTENANCE_DATE "
    "GAME_TIME LOCATION SCENE RESUME_SCENE KNOWN_DISCREPANCIES LAST_FULL_REVIEW_SAVE "
    "LAST_FULL_REVIEW_DATE NEXT_FULL_REVIEW_SAVE HOT_BASELINE_BYTES HOT_MEASUREMENT_METHOD "
    "CONTEXT_REVIEW_RESULT"
).split()
LINK = re.compile(r"\]\(([^)\n]+)\)")  # В комплекте используются обычные inline-ссылки.


def require(condition, message):
    if not condition:
        raise SystemExit(f"FAIL — {message}")


def links(root):
    count = 0
    for path in root.rglob("*.md"):
        if ".git" in path.relative_to(root).parts:
            continue
        for href in LINK.findall(path.read_text(encoding="utf-8")):
            url = urlsplit(href)
            if url.scheme or url.netloc:
                continue
            target = (path.parent / unquote(url.path)).resolve() if url.path else path
            error = f"{path.relative_to(root)} → {href}"
            require(root in target.parents and target.exists(), error)
            if url.fragment:
                headings = re.findall(r"^#+ (.+)$", target.read_text(encoding="utf-8"), re.M)
                anchors = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings}
                require(unquote(url.fragment) in anchors, error)
            if target.name.startswith("gm-") and not path.name.startswith("gm-"):
                require(path.name == "checkpoint.md" and target.name == "gm-state.md", error)
            count += 1
    return count


def check_metric(text, required, name):
    metric = text.partition("Состав метрики:")[2].split("\n")[0]
    require(sorted(re.findall(r"`([^`]+)`", metric)) == sorted(required),
            f"{name} — состав метрики")


def manifest(folder, required, optional):
    text = (folder / "checkpoint.md").read_text(encoding="utf-8")
    kind = "tiered" if optional else "compact"
    require(f"Формат контекста: {kind}" in text and "Сохранение: {{SAVE_NUMBER}}" in text,
            f"{folder.name} — формат или номер сейва")
    for field in FIELDS:
        require(text.count("{{" + field + "}}") == 1, f"{folder.name} — {field}")
    for heading, expected in (("Обязательные файлы для загрузки", required),
                              ("Дополнительные материалы", optional)):
        section = text.partition("## " + heading + "\n")[2].split("\n## ")[0]
        paths = [p for p in LINK.findall(section) if p != "../../AGENTS.md"]
        require(section and sorted(paths) == sorted(expected), f"{folder.name} — {heading}: {paths}")
    check_metric(text, required, folder.name)
    if optional:
        check_gm_links(folder)


def check_gm_links(folder):
    for source, target in (("hot/gm-state.md", "../warm/gm-index.md"),
                           ("warm/gm-index.md", "gm-notes.md")):
        require(target in LINK.findall((folder / source).read_text(encoding="utf-8")),
                f"{source} → {target}")


def snapshot(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def simulate(source, root):
    target = root / "roleplaying"
    shutil.copytree(source, target)
    for name in ("campaign", "campaign-tiered"):
        shutil.copytree(target / "templates" / name, target / "campaigns" / name)
    for path in ("campaigns/campaign/journal.md", "AGENTS.md"):
        with (target / path).open("a", encoding="utf-8") as file:
            file.write("\nЛокальные изменения\n")
    before = snapshot(target)
    (target / "context-maintenance.md").unlink()
    # Модель ручной сверки из README. Добавляем только недостающее.
    for relative in snapshot(source):
        if not (target / relative).exists():
            shutil.copyfile(source / relative, target / relative)
    require(snapshot(target) == before, "повторная установка изменила данные")
    return links(root)


def main(root):
    source = root / "roleplaying"
    require({p.name for p in (source / "campaigns").iterdir()} == {"README.md"},
            "проверять только дистрибутив без кампаний")
    for name, required, optional, details in (
        ("campaign", COMPACT, [], []),
        ("campaign-tiered", HOT, INDEXES, DETAILS),
    ):
        folder = source / "templates" / name
        diff = snapshot(folder).keys() ^ {"checkpoint.md", *required, *optional, *details}
        require(not diff, f"{name} — расхождение в составе файлов {sorted(diff)}")
        manifest(folder, required, optional)
    print(f"PASS — шаблоны, манифесты, ссылки дистрибутива ({links(root)})")
    with TemporaryDirectory() as tmp:
        count = simulate(source, Path(tmp).resolve())
        print(f"PASS — симуляция установки и повтора, ссылки после копирования ({count})")
    text = (root / "03-project-instructions.md").read_bytes().decode("utf-8")
    for key in ("{{REPOSITORY}}", "{{BRANCH}}"):
        require(text.count(key) == 1, f"03 — {key}")
    filled = text.replace("{{REPOSITORY}}", "a" * 39 + "/" + "b" * 100).replace("{{BRANCH}}", "c" * 64)
    sizes = f"03 — {len(text)} символов, после длинной подстановки {len(filled)}"
    require(max(len(text), len(filled)) < 8000, sizes)
    print("PASS —", sizes)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1])
