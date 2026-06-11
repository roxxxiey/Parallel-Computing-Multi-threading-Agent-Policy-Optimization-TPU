from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
BLUE = "2E74B5"
DARK_BLUE = "1F4D78"
LIGHT_BLUE = "E8EEF5"
LIGHT_GRAY = "F2F4F7"
MUTED = "666666"
INK = "222222"
WHITE = "FFFFFF"


def set_run_font(
    run,
    name: str = "Calibri",
    size: float | None = None,
    color: str | None = None,
    bold: bool | None = None,
    italic: bool | None = None,
) -> None:
    run.font.name = name
    run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), name)
    run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), name)
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), name)
    if size is not None:
        run.font.size = Pt(size)
    if color is not None:
        run.font.color.rgb = RGBColor.from_string(color)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def set_cell_shading(cell, fill: str) -> None:
    properties = cell._tc.get_or_add_tcPr()
    shading = properties.find(qn("w:shd"))
    if shading is None:
        shading = OxmlElement("w:shd")
        properties.append(shading)
    shading.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=80, start=120, bottom=80, end=120) -> None:
    properties = cell._tc.get_or_add_tcPr()
    margins = properties.first_child_found_in("w:tcMar")
    if margins is None:
        margins = OxmlElement("w:tcMar")
        properties.append(margins)
    for margin_name, value in (
        ("top", top),
        ("start", start),
        ("bottom", bottom),
        ("end", end),
    ):
        node = margins.find(qn(f"w:{margin_name}"))
        if node is None:
            node = OxmlElement(f"w:{margin_name}")
            margins.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_table_geometry(table, widths_dxa: list[int]) -> None:
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    properties = table._tbl.tblPr
    width = properties.find(qn("w:tblW"))
    if width is None:
        width = OxmlElement("w:tblW")
        properties.append(width)
    width.set(qn("w:w"), str(sum(widths_dxa)))
    width.set(qn("w:type"), "dxa")

    indent = properties.find(qn("w:tblInd"))
    if indent is None:
        indent = OxmlElement("w:tblInd")
        properties.append(indent)
    indent.set(qn("w:w"), "120")
    indent.set(qn("w:type"), "dxa")

    grid = table._tbl.tblGrid
    for child in list(grid):
        grid.remove(child)
    for value in widths_dxa:
        column = OxmlElement("w:gridCol")
        column.set(qn("w:w"), str(value))
        grid.append(column)

    for row in table.rows:
        for index, cell in enumerate(row.cells):
            cell.width = Inches(widths_dxa[index] / 1440)
            properties = cell._tc.get_or_add_tcPr()
            cell_width = properties.find(qn("w:tcW"))
            if cell_width is None:
                cell_width = OxmlElement("w:tcW")
                properties.append(cell_width)
            cell_width.set(qn("w:w"), str(widths_dxa[index]))
            cell_width.set(qn("w:type"), "dxa")
            set_cell_margins(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER


def add_page_field(paragraph) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for node in (begin, instruction, separate, text, end):
        run._r.append(node)
    set_run_font(run, size=9, color=MUTED)


def configure_styles(document: Document) -> None:
    section = document.sections[0]
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    section.header_distance = Inches(0.492)
    section.footer_distance = Inches(0.492)

    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal._element.rPr.rFonts.set(qn("w:ascii"), "Calibri")
    normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Calibri")
    normal.font.size = Pt(11)
    normal.font.color.rgb = RGBColor.from_string(INK)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.1

    heading_tokens = {
        "Heading 1": (16, BLUE, 16, 8),
        "Heading 2": (13, BLUE, 12, 6),
        "Heading 3": (12, DARK_BLUE, 8, 4),
    }
    for style_name, (size, color, before, after) in heading_tokens.items():
        style = document.styles[style_name]
        style.font.name = "Calibri"
        style._element.rPr.rFonts.set(qn("w:ascii"), "Calibri")
        style._element.rPr.rFonts.set(qn("w:hAnsi"), "Calibri")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(color)
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True

    caption = document.styles["Caption"]
    caption.font.name = "Calibri"
    caption._element.rPr.rFonts.set(qn("w:ascii"), "Calibri")
    caption._element.rPr.rFonts.set(qn("w:hAnsi"), "Calibri")
    caption.font.size = Pt(9)
    caption.font.italic = True
    caption.font.color.rgb = RGBColor.from_string(MUTED)
    caption.paragraph_format.space_before = Pt(4)
    caption.paragraph_format.space_after = Pt(8)
    caption.paragraph_format.keep_with_next = True

    code = document.styles.add_style("Code", 1)
    code.font.name = "Courier New"
    code._element.rPr.rFonts.set(qn("w:ascii"), "Courier New")
    code._element.rPr.rFonts.set(qn("w:hAnsi"), "Courier New")
    code.font.size = Pt(8.5)
    code.paragraph_format.space_before = Pt(4)
    code.paragraph_format.space_after = Pt(6)
    code.paragraph_format.line_spacing = 1.0

    for list_style_name in ("List Bullet", "List Number"):
        style = document.styles[list_style_name]
        style.font.name = "Calibri"
        style.font.size = Pt(11)
        style.paragraph_format.left_indent = Inches(0.5)
        style.paragraph_format.first_line_indent = Inches(-0.25)
        style.paragraph_format.space_after = Pt(8)
        style.paragraph_format.line_spacing = 1.167


def set_header_footer(document: Document, label: str) -> None:
    section = document.sections[0]
    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    header.paragraph_format.space_after = Pt(0)
    run = header.add_run(label)
    set_run_font(run, size=9, color=MUTED)

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    footer.paragraph_format.space_before = Pt(0)
    prefix = footer.add_run("Страница ")
    set_run_font(prefix, size=9, color=MUTED)
    add_page_field(footer)


def add_cover(
    document: Document,
    lab_number: int,
    title: str,
    subtitle: str,
) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(44)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("САНКТ-ПЕТЕРБУРГСКИЙ\nЭЛЕКТРОТЕХНИЧЕСКИЙ УНИВЕРСИТЕТ «ЛЭТИ»")
    set_run_font(run, size=12, bold=True, color=DARK_BLUE)

    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(88)
    paragraph.paragraph_format.space_after = Pt(8)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(f"ЛАБОРАТОРНАЯ РАБОТА № {lab_number}")
    set_run_font(run, size=13, bold=True, color=MUTED)

    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(10)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(title)
    set_run_font(run, size=25, bold=True, color=DARK_BLUE)

    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(10)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(subtitle)
    set_run_font(run, size=14, color=BLUE)

    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(96)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("Дисциплина: «Параллельные вычисления»\nЯзык реализации: Python")
    set_run_font(run, size=11, color=INK)

    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(72)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("Санкт-Петербург\n2026")
    set_run_font(run, size=11, color=MUTED)
    document.add_page_break()


def add_paragraph(document: Document, text: str, bold_prefix: str | None = None):
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if bold_prefix and text.startswith(bold_prefix):
        first = paragraph.add_run(bold_prefix)
        set_run_font(first, bold=True)
        rest = paragraph.add_run(text[len(bold_prefix) :])
        set_run_font(rest)
    else:
        run = paragraph.add_run(text)
        set_run_font(run)
    return paragraph


def add_bullets(document: Document, items: Iterable[str]) -> None:
    for item in items:
        paragraph = document.add_paragraph(style="List Bullet")
        paragraph.paragraph_format.keep_together = True
        run = paragraph.add_run(item)
        set_run_font(run)


def add_note(document: Document, title: str, text: str) -> None:
    table = document.add_table(rows=1, cols=1)
    set_table_geometry(table, [9360])
    cell = table.cell(0, 0)
    set_cell_shading(cell, LIGHT_BLUE)
    paragraph = cell.paragraphs[0]
    paragraph.paragraph_format.space_after = Pt(0)
    first = paragraph.add_run(f"{title}. ")
    set_run_font(first, bold=True, color=DARK_BLUE)
    second = paragraph.add_run(text)
    set_run_font(second)
    document.add_paragraph().paragraph_format.space_after = Pt(0)


def add_table(
    document: Document,
    headers: list[str],
    rows: list[list[str]],
    widths_dxa: list[int],
) -> None:
    table = document.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    set_table_geometry(table, widths_dxa)
    table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    for index, header in enumerate(headers):
        cell = table.rows[0].cells[index]
        set_cell_shading(cell, LIGHT_BLUE)
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.paragraph_format.line_spacing = 1.0
        run = paragraph.add_run(header)
        set_run_font(run, size=9.5, bold=True, color=DARK_BLUE)
    for row_values in rows:
        row = table.add_row()
        for index, value in enumerate(row_values):
            cell = row.cells[index]
            paragraph = cell.paragraphs[0]
            paragraph.alignment = (
                WD_ALIGN_PARAGRAPH.LEFT if index == 0 else WD_ALIGN_PARAGRAPH.CENTER
            )
            paragraph.paragraph_format.space_before = Pt(0)
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = 1.0
            run = paragraph.add_run(str(value))
            set_run_font(run, size=9.5)
    set_table_geometry(table, widths_dxa)
    document.add_paragraph().paragraph_format.space_after = Pt(0)


def add_figure(
    document: Document,
    path: Path,
    caption: str,
    width: float = 6.2,
) -> None:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.keep_with_next = True
    run = paragraph.add_run()
    run.add_picture(str(path), width=Inches(width))
    caption_paragraph = document.add_paragraph(caption, style="Caption")
    caption_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER


def add_code(document: Document, code: str) -> None:
    table = document.add_table(rows=1, cols=1)
    set_table_geometry(table, [9360])
    cell = table.cell(0, 0)
    set_cell_shading(cell, LIGHT_GRAY)
    paragraph = cell.paragraphs[0]
    paragraph.style = document.styles["Code"]
    paragraph.paragraph_format.keep_together = True
    run = paragraph.add_run(code.rstrip())
    set_run_font(run, name="Courier New", size=8.5)
    document.add_paragraph().paragraph_format.space_after = Pt(0)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def extract_function(path: Path, function_name: str, max_lines: int = 22) -> str:
    lines = path.read_text(encoding="utf-8").splitlines()
    start = next(
        index
        for index, line in enumerate(lines)
        if line.startswith(f"def {function_name}") or line.startswith(f"    def {function_name}")
    )
    base_indent = len(lines[start]) - len(lines[start].lstrip())
    selected = [lines[start]]
    for line in lines[start + 1 :]:
        stripped = line.lstrip()
        indent = len(line) - len(stripped)
        if stripped and indent <= base_indent and (
            stripped.startswith("def ") or stripped.startswith("class ")
        ):
            break
        selected.append(line)
        if len(selected) >= max_lines:
            selected.append("    # ...")
            break
    common_indent = min(
        (len(line) - len(line.lstrip()) for line in selected if line.strip()),
        default=0,
    )
    return "\n".join(line[common_indent:] for line in selected)


def add_common_intro(
    document: Document,
    goal: str,
    tasks: list[str],
) -> None:
    document.add_heading("1. Цель и постановка задачи", level=1)
    add_paragraph(document, goal, "Цель работы")
    add_paragraph(document, "Для достижения цели решены следующие задачи:")
    add_bullets(document, tasks)


def build_lab1() -> None:
    lab = ROOT / "lab-1"
    document = Document()
    configure_styles(document)
    set_header_footer(document, "Лабораторная работа № 1 · многопроцессная среда")
    add_cover(
        document,
        1,
        "Многопроцессная многоагентная городская среда",
        "Доставка груза в условиях неопределенного трафика",
    )
    add_common_intro(
        document,
        "Цель работы — получить практические навыки разработки многоагентной среды "
        "с неопределенностью и организации параллельного выполнения с помощью "
        "модуля multiprocessing.",
        [
            "сформировать карту города размером не менее 30×30;",
            "разделить вычисление действий доставщика и транспортных ботов между процессами;",
            "реализовать правила перекрестков, тупиков, остановки и срока жизни ботов;",
            "реализовать три стратегии доставщика и обработку аварий;",
            "измерить вероятность доставки и среднее число шагов при разной интенсивности трафика;",
            "подготовить графики и визуализацию движения.",
        ],
    )

    document.add_heading("2. Модель городской среды", level=1)
    add_paragraph(
        document,
        "Среда является дискретной синхронной моделью. За один такт каждый участник "
        "формирует намерение перемещения, после чего координатор одновременно применяет "
        "действия и разрешает конфликты. Такой порядок исключает зависимость результата "
        "от очередности обхода объектов.",
    )
    add_figure(document, lab / "results/city_map.png", "Рисунок 1 — Карта городской среды", 5.5)
    add_table(
        document,
        ["Код", "Назначение"],
        [
            ["0", "дорога"],
            ["1", "стена"],
            ["2", "три стартовые клетки доставщика"],
            ["3", "пять точек появления транспортных ботов"],
            ["4", "точка доставки"],
        ],
        [1500, 7860],
    )
    add_paragraph(
        document,
        "Карта имеет размер 31×31. Дороги образуют связную решетку, поэтому из каждой "
        "стартовой клетки существует маршрут к цели. Для выбора кратчайшего направления "
        "предварительно вычисляются расстояния BFS от цели до всех дорожных клеток.",
    )

    document.add_heading("2.1. Поведение транспортных ботов", level=2)
    add_bullets(
        document,
        [
            "бот появляется независимо на каждой клетке 3 с заданной вероятностью p;",
            "при создании назначается срок жизни от 15 до 150 тактов;",
            "в коридоре бот продолжает движение без немедленного разворота;",
            "в тупике выбирается единственный выход;",
            "на перекрестке с вероятностью 10% бот останавливается и на следующем такте разворачивается;",
            "остальные допустимые направления выбираются равновероятно.",
        ],
    )
    document.add_heading("2.2. Столкновения", level=2)
    add_paragraph(
        document,
        "Авария фиксируется, если два участника выбирают одну целевую клетку, меняются "
        "клетками за один такт или один участник въезжает в неподвижного. Столкнувшиеся "
        "боты удаляются. Столкновение доставщика завершает эпизод как неуспешный.",
    )

    document.add_heading("3. Организация многопроцессных вычислений", level=1)
    add_paragraph(
        document,
        "Координатор запускает два постоянных дочерних процесса через контекст spawn. "
        "Первый процесс получает состояние доставщика и возвращает действие выбранной "
        "стратегии. Второй получает список ботов, занятые клетки и вероятность генерации, "
        "после чего возвращает намерения движения. Обмен выполняется через очереди.",
    )
    add_table(
        document,
        ["Компонент", "Ответственность"],
        [
            ["Основной процесс", "хранение состояния, синхронизация, столкновения, метрики"],
            ["delivery-agent-process", "выбор действия доставщика"],
            ["traffic-bot-process", "генерация и планирование движения ботов"],
        ],
        [2700, 6660],
    )
    add_note(
        document,
        "Практическая деталь",
        "Процессы не пересоздаются на каждом шаге и эпизоде одной конфигурации. "
        "Это уменьшает накладные расходы и позволяет явно наблюдать разные PID в CLI.",
    )
    add_code(
        document,
        "self._agent_commands.put(agent_snapshot)\n"
        "self._bot_commands.put(bot_snapshot)\n"
        "decision = self._receive(self._agent_results, \"agent\")\n"
        "bot_intents = self._receive(self._bot_results, \"bot\")\n"
        "crashed = resolve_bot_collisions(bot_intents)\n"
        "agent_crash = agent_collisions(agent_origin, agent_target, bot_intents)",
    )

    document.add_heading("4. Стратегии доставщика", level=1)
    add_table(
        document,
        ["Стратегия", "Правило"],
        [
            ["balanced", "50% прямо, 25% налево, 20% направо, 5% разворот"],
            ["right_priority", "40% направо, 30% прямо, 25% налево, 5% разворот"],
            ["shortest_path", "минимизация BFS-расстояния до цели, 2% остановок"],
        ],
        [2300, 7060],
    )
    add_paragraph(
        document,
        "Для вероятностных стратегий остановка на перекрестке устанавливает флаг "
        "отложенного разворота. На следующем шаге выбирается противоположное направление, "
        "что соответствует формулировке задания.",
    )

    document.add_heading("5. Эксперимент", level=1)
    add_paragraph(
        document,
        "Для каждой из трех стратегий выполнено по 40 эпизодов при p = 0,005; 0,02; "
        "0,05. Стартовые клетки перебирались циклически. Максимальная продолжительность "
        "эпизода составляла 300 шагов, seed — 2026.",
    )
    add_paragraph(
        document,
        "Вероятность успеха вычислялась как отношение числа доставок к числу эпизодов. "
        "Среднее число шагов вычислялось только для успешных доставок, чтобы тайм-ауты "
        "и ранние аварии не искажали длину маршрута.",
    )
    metrics = read_csv(lab / "results/metrics.csv")
    add_table(
        document,
        ["Стратегия", "p", "Успех", "Шаги"],
        [
            [
                row["strategy"],
                f"{float(row['spawn_probability']):.3f}",
                f"{float(row['success_rate']) * 100:.1f}%",
                f"{float(row['mean_steps_success']):.1f}",
            ]
            for row in metrics
            if float(row["spawn_probability"]) == 0.02
        ],
        [3000, 1500, 2200, 2660],
    )
    add_figure(
        document,
        lab / "results/success_rate.png",
        "Рисунок 2 — Зависимость вероятности доставки от интенсивности трафика",
    )
    add_figure(
        document,
        lab / "results/mean_steps.png",
        "Рисунок 3 — Среднее число шагов успешной доставки",
    )

    document.add_heading("6. Визуализация движения", level=1)
    add_figure(
        document,
        lab / "results/trajectory.png",
        "Рисунок 4 — Состояния демонстрационного эпизода",
        5.8,
    )
    add_paragraph(
        document,
        "Полная анимация сохранена в файле results/episode.gif. Синий квадрат обозначает "
        "доставщика, красные маркеры — транспортных ботов, зеленая клетка — цель.",
    )

    document.add_heading("7. Тестирование", level=1)
    add_bullets(
        document,
        [
            "проверка размера карты, количества специальных клеток и связности маршрутов;",
            "проверка уменьшения расстояния кратчайшей стратегией;",
            "столкновение двух ботов в одной целевой клетке;",
            "встречное перемещение с обменом клетками;",
            "столкновение доставщика и бота.",
        ],
    )
    add_paragraph(
        document,
        "Команда uv run pytest -q завершилась успешно: 6 тестов пройдено.",
    )

    document.add_heading("8. Выводы", level=1)
    add_paragraph(
        document,
        "Разработана воспроизводимая многопроцессная многоагентная среда, в которой "
        "решения доставщика и ботов действительно вычисляются разными процессами. "
        "Эксперимент подтвердил снижение надежности при росте интенсивности трафика. "
        "Кратчайшая стратегия оказалась наиболее устойчивой: при p = 0,02 она обеспечила "
        "80% успешных доставок против 17,5% и 10% у вероятностных стратегий. Результат "
        "объясняется меньшим временем нахождения на карте и, следовательно, меньшим "
        "накопленным риском аварии.",
    )
    add_paragraph(
        document,
        "Исходный код, README, карта, CSV, графики и анимация находятся в каталоге lab-1.",
    )
    document.save(lab / "report.docx")


def build_lab2() -> None:
    lab = ROOT / "lab-2"
    document = Document()
    configure_styles(document)
    set_header_footer(document, "Лабораторная работа № 2 · оптимизация политики")
    add_cover(
        document,
        2,
        "Оптимизация стратегии агента",
        "Многопоточная среда, Q-learning и SARSA",
    )
    add_common_intro(
        document,
        "Цель работы — исследовать настройку стратегий нескольких доставщиков в "
        "многоагентной среде с неопределенностью и применить алгоритмы Q-learning и "
        "SARSA при многопоточном вычислении действий.",
        [
            "реализовать доставку одним, двумя и тремя агентами;",
            "выделить отдельный поток каждому доставщику и отдельный поток ботам;",
            "сформировать состояние из координат и обзора на две клетки;",
            "реализовать исходную стратегию, Q-learning и SARSA;",
            "сравнить надежность и длину маршрутов при разной интенсивности трафика;",
            "сопоставить финальные политики для разного числа доставщиков.",
        ],
    )

    document.add_heading("2. Среда и потоки", level=1)
    add_figure(document, lab / "results/city_map.png", "Рисунок 1 — Карта трех маршрутов", 5.5)
    add_paragraph(
        document,
        "На карте расположены три старта в нижней части и три цели в верхней. Цели "
        "назначаются в обратном порядке, поэтому крайние доставщики пересекают город, "
        "а центральный движется преимущественно по вертикальному маршруту.",
    )
    add_paragraph(
        document,
        "Для каждого доставщика создается отдельный ThreadPoolExecutor с одним worker. "
        "Боты обслуживаются еще одним однопоточным executor. На каждом такте координатор "
        "параллельно запрашивает намерения, затем применяет их одновременно.",
    )
    document.add_page_break()
    add_table(
        document,
        ["Поток", "Вычисление"],
        [
            ["delivery-agent-0", "действие первого доставщика"],
            ["delivery-agent-1", "действие второго доставщика"],
            ["delivery-agent-2", "действие третьего доставщика"],
            ["traffic-bots", "генерация и движение транспортных ботов"],
        ],
        [3000, 6360],
    )

    document.add_heading("3. Состояние, действия и награда", level=1)
    add_paragraph(
        document,
        "Состояние включает строку и столбец, предыдущее направление и восемь значений "
        "локального обзора: по две клетки вверх, вправо, вниз и влево. Значение 0 означает "
        "свободную дорогу, 1 — стену или границу, 2 — транспортное средство.",
    )
    add_paragraph(
        document,
        "Множество действий: UP, RIGHT, DOWN, LEFT, STOP. Координаты обеспечивают знание "
        "положения на карте, а локальный обзор позволяет отличать состояния с трафиком.",
    )
    add_table(
        document,
        ["Событие", "Награда"],
        [
            ["обычный шаг", "−1 + 5·(d_old − d_new)"],
            ["доставка", "+100"],
            ["авария", "−100"],
            ["движение в стену", "дополнительно −5"],
            ["тайм-аут", "дополнительно −10"],
        ],
        [4400, 4960],
    )
    add_note(
        document,
        "Потенциальная коррекция",
        "Положительное изменение расстояния делает маршрут длиной 40–50 шагов "
        "обучаемым, не меняя приоритет терминальных событий доставки и аварии.",
    )

    document.add_heading("4. Алгоритмы оптимизации", level=1)
    add_paragraph(
        document,
        "Каждый доставщик имеет независимую Q-таблицу. Для невстречавшихся сочетаний "
        "локального трафика значения инициализируются целевым prior по BFS-расстоянию. "
        "Исходная политика также направлена к цели, но с вероятностью 35% выбирает другое "
        "допустимое действие.",
    )
    document.add_heading("4.1. Q-learning", level=2)
    add_code(
        document,
        "Q(s,a) <- Q(s,a) + alpha *\n"
        "    (reward + gamma * max_a Q(next_state, a) - Q(s,a))",
    )
    add_paragraph(
        document,
        "Q-learning является off-policy алгоритмом: обновление ориентировано на лучшее "
        "следующее действие независимо от фактически выбранного исследовательского шага.",
    )
    document.add_heading("4.2. SARSA", level=2)
    add_code(
        document,
        "Q(s,a) <- Q(s,a) + alpha *\n"
        "    (reward + gamma * Q(next_state, next_action) - Q(s,a))",
    )
    add_paragraph(
        document,
        "SARSA является on-policy алгоритмом и учитывает действие, реально выбранное "
        "epsilon-жадной политикой. Параметры обоих методов: alpha = 0,18, gamma = 0,97; "
        "epsilon уменьшается от 0,35 до 0,03.",
    )
    add_code(
        document,
        extract_function(lab / "src/lab2/learning.py", "update_q_learning", 18),
    )

    document.add_heading("5. Методика эксперимента", level=1)
    add_bullets(
        document,
        [
            "число доставщиков: 1, 2 и 3;",
            "обучение Q-learning и SARSA по 300 эпизодов при p = 0,02;",
            "оценка исходной и двух обученных политик при p = 0,005; 0,02; 0,05;",
            "40 оценочных эпизодов на конфигурацию;",
            "максимум 180 шагов, seed = 2026;",
            "успех считается по каждой отдельной доставке.",
        ],
    )
    add_figure(
        document,
        lab / "results/training_curves.png",
        "Рисунок 2 — Скользящие средние награды и доли доставок в обучении",
    )

    document.add_heading("6. Результаты", level=1)
    metrics = read_csv(lab / "results/metrics.csv")
    compact_rows = []
    for agent_count in ("1", "2", "3"):
        for probability in ("0.005", "0.02", "0.05"):
            selected = [
                row
                for row in metrics
                if row["agent_count"] == agent_count
                and float(row["spawn_probability"]) == float(probability)
            ]
            by_algorithm = {row["algorithm"]: row for row in selected}
            compact_rows.append(
                [
                    agent_count,
                    f"{float(probability):.3f}",
                    f"{float(by_algorithm['baseline']['success_rate']) * 100:.1f}%",
                    f"{float(by_algorithm['q_learning']['success_rate']) * 100:.1f}%",
                    f"{float(by_algorithm['sarsa']['success_rate']) * 100:.1f}%",
                ]
            )
    add_table(
        document,
        ["Агенты", "p", "Исходная", "Q-learning", "SARSA"],
        compact_rows,
        [1300, 1300, 2200, 2280, 2280],
    )
    add_figure(
        document,
        lab / "results/performance_agents_1.png",
        "Рисунок 3 — Результаты для одного доставщика",
    )
    add_figure(
        document,
        lab / "results/performance_agents_2.png",
        "Рисунок 4 — Результаты для двух доставщиков",
    )
    add_figure(
        document,
        lab / "results/performance_agents_3.png",
        "Рисунок 5 — Результаты для трех доставщиков",
    )
    add_paragraph(
        document,
        "Для одного доставщика Q-learning достиг 100% при низком трафике, а SARSA "
        "оказалась надежнее при p = 0,05. Для двух доставщиков Q-learning обеспечил "
        "71,2% при p = 0,05 против 53,8% исходной политики и сократил средний успешный "
        "маршрут примерно с 55,6 до 33,5 шага.",
    )
    add_paragraph(
        document,
        "При трех доставщиках SARSA заметно превзошла Q-learning: при p = 0,02 получено "
        "76,7% против 48,3%. On-policy обновление лучше учитывает исследовательские "
        "действия и взаимное влияние агентов. Q-learning сформировал более агрессивную "
        "политику и чаще попадал в конфликты.",
    )

    document.add_heading("7. Сравнение финальных политик", level=1)
    add_figure(
        document,
        lab / "results/policy_actions.png",
        "Рисунок 6 — Распределение жадных действий в обученных Q-таблицах",
    )
    add_paragraph(
        document,
        "Для одного и двух доставщиков доминируют направления UP и RIGHT. При трех "
        "доставщиках доля LEFT возрастает примерно до 21,5–21,9%, поскольку один из "
        "крайних агентов должен пересечь карту справа налево. Доля STOP составляет "
        "около 6,8–9,7% и отражает реакцию на локально наблюдаемый трафик.",
    )

    document.add_heading("8. Визуализация", level=1)
    add_figure(
        document,
        lab / "results/trajectory.png",
        "Рисунок 7 — Состояния эпизода с тремя доставщиками",
        5.8,
    )
    add_paragraph(
        document,
        "Полная анимация находится в results/episode.gif. Доставщики показаны разными "
        "цветами и номерами, транспортные боты — красными маркерами.",
    )

    document.add_heading("9. Тестирование", level=1)
    add_bullets(
        document,
        [
            "достижимость трех пар старт–цель;",
            "размер вектора состояния и наличие обзора на две клетки;",
            "фактическое использование различных выделенных потоков;",
            "численные формулы обновления Q-learning и SARSA.",
        ],
    )
    add_paragraph(
        document,
        "Команда uv run pytest -q завершилась успешно: 5 тестов пройдено.",
    )

    document.add_heading("10. Выводы", level=1)
    add_paragraph(
        document,
        "Создана многопоточная многоагентная среда с одним, двумя и тремя доставщиками. "
        "Каждый доставщик и подсистема ботов работают в выделенных потоках, а действия "
        "применяются синхронно. Реализованы независимые табличные политики Q-learning "
        "и SARSA с локальным наблюдением транспорта.",
    )
    add_paragraph(
        document,
        "Оптимизация в большинстве конфигураций повысила надежность и сократила длину "
        "успешного маршрута. Лучший алгоритм зависит от числа агентов: Q-learning особенно "
        "эффективен для двух доставщиков, а SARSA устойчивее при трех, когда действия "
        "агентов сильнее влияют друг на друга. Рост интенсивности трафика снижает "
        "вероятность доставки для всех политик.",
    )
    add_paragraph(
        document,
        "Исходный код, README, Q-таблицы, CSV, графики и анимация находятся в каталоге lab-2.",
    )
    document.save(lab / "report.docx")


def main() -> None:
    build_lab1()
    build_lab2()
    print("Created lab-1/report.docx and lab-2/report.docx")


if __name__ == "__main__":
    main()
