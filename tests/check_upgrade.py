"""Проверка инструкции перехода с чистого v1.2.0. Только чтение дистрибутивов."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from check_kit import require, snapshot
from fixtures import make


START = "## Живой мир и честная игра\n"
NEXT = "## Начало сессии и ленивая загрузка\n"


def insert_once(text, block):
    if START in text:
        return text
    require(text.count(NEXT) == 1, "неоднозначное место вставки")
    return text.replace(NEXT, block + NEXT)


def main(previous):
    kit = Path(__file__).resolve().parents[1]
    rules = Path("roleplaying/AGENTS.md")
    project = "03-project-instructions.md"
    old = (previous / rules).read_text(encoding="utf-8")
    new = (kit / rules).read_text(encoding="utf-8")
    require(START not in old and new.count(START) == 1, "нужны v1.2.0 и v1.3.0")
    require(new.count(NEXT) == 1 and new.index(START) < new.index(NEXT), "границы раздела")
    block = new[new.index(START):new.index(NEXT)]
    require(insert_once(old, block) == new, "одной вставки недостаточно")
    require((previous / project).read_bytes() == (kit / project).read_bytes(),
            "нужно обновить инструкции проекта")

    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        target = root / rules
        target.parent.mkdir()
        # Не копируем кампании из переданного каталога.
        make(target.parent / "campaigns/mist", "long")
        local = "\n## Мой календарь\n\nВ неделе пять дней.\n"
        target.write_text(old + local, encoding="utf-8")
        before = snapshot(root)
        for _ in range(2):
            target.write_text(insert_once(target.read_text(encoding="utf-8"), block),
                              encoding="utf-8")
            require(target.read_text(encoding="utf-8") == new + local, "потеря правил или дубль")
            require(snapshot(root) == {**before, rules.as_posix(): target.read_bytes()},
                    "изменились другие файлы")
    print("PASS — переход с v1.2.0, повтор, местные правила, кампания и инструкции проекта")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path, help="корень распакованного v1.2.0")
    main(parser.parse_args().previous)
