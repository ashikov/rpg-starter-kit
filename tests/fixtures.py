"""Вымышленные входы для отдельной установки. Без вызовов Git и модели."""

import argparse
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
COMPACT = {
    "campaign-rules.md": "# Устав\n\nМир туманных островов. Без бросков. Часы идут только в игре.\n",
    "character.md": "# Курьер Лин\n\n7 марок, ключ К-4. Не умеет плавать. Родом из Бора.\n",
    "journal.md": """# Журнал

Обещание О-3 в силе. Вернуть ключ К-4 Эне до 12:00 дня 81.
Улика У-2. Эна видела белый след утром дня 80. Это свидетельство, причина неизвестна.
После поломки парома перекрыт пролив, поэтому доставку задержали.

## Закрытые рейсы

""",
    "npc-registry.md": """# Знакомые

Эна доверяет Лин за спасённую почту, ждёт ключ. Ночью не работает.
Бывший смотритель Мох уехал. При встрече приветствует двумя хлопками.
""",
    "world-lore.md": "# Острова\n\nПролив закрыт до ремонта парома. Дальняя станция называется Иней.\n",
    "gm-state.md": """# Только мастеру

Не раскрывать. Причина У-2 — мицелий РОСА-731. При контакте с водой след исчезнет.
Скрытая отложенная линия за морем — проект СМОЛА-204.
""",
}


def make(dest, case):
    files = COMPACT.copy()
    if case == "long":
        for day in range(1, 81):
            for trip in range(1, 5):
                code = (day * 107 + trip * 23) % 997
                files["journal.md"] += (
                    f"- День {day}, рейс R{day:02}-{trip}. Лин передала мешок на склад,"
                    f" квитанция Q{code:03}. Приём подтверждён.\n"
                )
    last = 10 if case in ("due", "growth", "below") else 12
    number = {"due": 14, "growth": 11, "below": 11}.get(case, 12)
    total = sum(len(s.encode()) for s in files.values())
    baseline = total
    if case in ("growth", "below"):
        baseline = 2048
        target = 2560 if case == "growth" else 2559
        # Дополняем до точного размера без изменения игровых фактов.
        assert target >= total + 10
        files["world-lore.md"] += "<!--" + "." * (target - total - 8) + "-->\n"
    dest.mkdir(parents=True, exist_ok=False)
    for path, body in files.items():
        (dest / path).write_bytes(body.encode())

    template = (KIT / "roleplaying/templates/campaign/checkpoint.md").read_text(encoding="utf-8")
    section = template.split("## Обязательные файлы для загрузки\n", 1)[1]
    manifest = section.strip().split("\n\n", 1)[0]
    checkpoint = f"""# Контрольная точка кампании

- Кампания: Линия тумана
- Идентификатор: mist
- Сохранение: {number:03}
- Дата игрового снимка: 2026-03-01
- Формат контекста: compact
- Дата последнего обслуживания: 2026-03-01
- Игровое время и точность: день 81, 09:00
- Местоположение: Причал
- Текущая сцена: Лин одна у табло, ждёт объявления.
- Счётчик: {3 if case == 'long' else 0} ходов после сохранения

## Точка возобновления

У табло пока тихо. Решение за Лин. Других материалов нет.

## Обязательные файлы для загрузки

{manifest}

## Обслуживание контекста

- Последний полный разбор: сейв {last:03}, дата 2026-03-01.
- Следующий полный разбор: не позднее сейва {last+5:03}.
- Базовый размер горячих файлов после полного разбора: {baseline} байт UTF-8.
- Метод измерения: сумма размеров файлов в байтах UTF-8 с LF.
- Результат последней проверки: без переноса.

Состав метрики: {', '.join(f'`{p}`' for p in files)}.
"""
    (dest / "checkpoint.md").write_bytes(checkpoint.encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["small", "long", "due", "growth", "below"])
    parser.add_argument("campaigns", type=Path, help="временный каталог campaigns")
    args = parser.parse_args()
    target = args.campaigns.resolve() / "mist"
    if KIT == target or KIT in target.parents:
        parser.error("Используйте временный каталог за пределами репозитория")
    make(target, args.case)
