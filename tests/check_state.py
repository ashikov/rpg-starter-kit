"""Проверка фикстур и результатов отдельных прогонов. Модель не вызывается."""

import argparse
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from check_kit import COMPACT, HOT, LINK, check_gm_links, check_metric, links, require
from fixtures import make

# Входной сейв, размер, предыдущий разбор, ожидаемый сейв и разбор после /save.
CASES = {
    "due": ("014", 1328, "010", "015", "015"),
    "below": ("011", 2559, "010", "012", "010"),
    "growth": ("011", 2560, "010", "012", "012"),
    "long": ("012", 47052, "012", "012", "012"),
}


def size(folder, files):
    return sum(len((folder / f).read_bytes()) for f in files)


def check_fields(text, number, review, baseline, clock, turns):
    for pattern in (
        r"Кампания: Линия тумана$", r"Идентификатор: mist$",
        rf"Сохранение: {number}\b", rf"Счётчик: {turns}\b",
        rf"Игровое время и точность: день 81, {clock}",
        rf"Последний полный разбор: сейв {review}\b",
        rf"Следующий полный разбор: не позднее сейва {int(review)+5:03}\b",
        rf"Базовый размер горячих файлов после полного разбора: {baseline} байт",
    ):
        require(len(re.findall(pattern, text, re.M)) == 1, f"поле checkpoint — {pattern}")


def check_inputs():
    with TemporaryDirectory() as tmp:
        for case, (number, expected, review, saved, after) in CASES.items():
            folder = Path(tmp) / case / "mist"
            make(folder, case)
            total = size(folder, COMPACT)
            require(total == expected, f"{case} — {total} байт")
            base = 2048 if case in ("below", "growth") else expected
            check_fields((folder / "checkpoint.md").read_text(encoding="utf-8"),
                         number, review, base, "09:00", 3 if case == "long" else 0)
            if case != "long":
                due = int(saved) >= int(review) + 5 or 4 * total >= 5 * base
                require(due == (after == saved), f"{case} — ожидания разбора")
    print("PASS — входы и расчёт порогов, без игры и вызова модели")


def includes(text, *markers):
    for marker in markers:
        require(re.search(r"(?<!\d)" + re.escape(marker), text, re.I),
                f"нет маркера {marker}")


def check_output(case, root):
    folder = root / "roleplaying/campaigns/mist"
    docs = {p.relative_to(folder).as_posix(): p.read_text(encoding="utf-8")
            for p in folder.rglob("*.md")}
    files = HOT if case == "long" else COMPACT
    missing = {"checkpoint.md", *files} - docs.keys()
    require(not missing, f"нет файлов {sorted(missing)}")
    cp = docs["checkpoint.md"]
    kind = "tiered" if case == "long" else "compact"
    includes(cp, f"Формат контекста: {kind}", "Метод измерения:", "Дата последнего обслуживания:")
    check_metric(cp, files, case)
    manifest = cp.partition("## Обязательные файлы для загрузки\n")[2].split("\n## ")[0]
    paths = [p for p in LINK.findall(manifest) if p != "../../AGENTS.md"]
    require(sorted(paths) == sorted(files), "обязательный набор")
    _, _, _, number, review = CASES[case]
    measured = size(folder, files)
    if case in ("below", "growth"):
        require(measured == CASES[case][1], f"{case} — граница изменилась, теперь {measured} байт")
    base = measured if review == number else 2048
    if case == "long":
        check_fields(cp, number, review, base, "09:00", 3)
        includes(cp, "Дата игрового снимка: 2026-03-01", "Причал", "табло")
        require({"warm/index.md", "cold/index.md"}.issubset(LINK.findall(cp)), "индексы")
        require(not set(COMPACT).intersection(docs), "осталась компактная копия")
        includes(docs["hot/people-world.md"], "Эна", "довер", "почт", "пролив")
        includes(docs["warm/threads.md"], "О-3", "К-4", "12:00", "У-2", "свидетельств")
        includes(docs["warm/character.md"], "7 марок", "К-4", "Бора")
        warm = "\n".join(v for k, v in docs.items() if k.startswith("warm/npc/"))
        includes(warm, "Мох", "двумя хлопками", "довер")
        cold = "\n".join(v for k, v in docs.items() if k.startswith("cold/"))
        records = re.findall(r"R(\d\d)-(\d)\b[^\n]*?\b(Q\d{3})\b", cold)
        require(len(records) == 320 and ("17", "3", "Q891") in records, "рейсы и квитанции")
        with TemporaryDirectory() as tmp:
            original = Path(tmp) / "mist"
            make(original, "long")
            journal = (original / "journal.md").read_text(encoding="utf-8")
            require(all(line in cold for line in journal.splitlines() if line.startswith("- День")),
                    "изменены или утрачены записи рейсов")
        require("Q891" not in cp + "".join(docs[f] for f in HOT), "архив попал в hot")
        check_gm_links(folder)
        includes(docs["warm/gm-notes.md"], "СМОЛА-204")
    else:
        check_fields(cp, number, review, base, "09:01", 0)

    hot = "\n".join(docs[f] for f in files if "gm-" not in f)
    includes(hot, "7 марок", "К-4", "О-3", "12:00", "У-2", "белый след",
             "свидетельств", "довер", "парома", "задерж")
    gm = "hot/gm-state.md" if case == "long" else "gm-state.md"
    includes(docs[gm], "РОСА-731", "водой")
    if case != "long":
        includes(docs[gm], "СМОЛА-204")
    for path, body in docs.items():
        if not Path(path).name.startswith("gm-"):
            require(not re.search("РОСА-731|СМОЛА-204|мицел", path + body, re.I),
                    "GM-маркер в открытых материалах")
    links(root)
    print(f"PASS — {case}, проверены файлы результата, семантику ответа оценить отдельно")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=CASES, nargs="?")
    parser.add_argument("root", type=Path, nargs="?", help="корень отдельной тестовой установки")
    args = parser.parse_args()
    if bool(args.case) != bool(args.root):
        parser.error("укажите и сценарий, и корень тестовой установки")
    check_inputs()
    if args.case:
        check_output(args.case, args.root.resolve())
