# master_analyzer_FIXED.py

import pandas as pd
import re
from collections import Counter
from src.config_ import AppConfig
from src.article_normalizer import ArticleNormalizer 
from typing import List, Dict, Set, Tuple, Optional

# --- НАСТРОЙКИ ---
FILE_PATH = 'data/ostec_matching_table.xlsx'
SHEET_NAME = 'list'
COMPETITOR_COL = 'Артикул конкурента'
OSTEC_COL = 'Артикул OSTEC'
OSTEC_NAME_COL = 'Наименование OSTEC новое'
STANDALONE_WORDS_FOR_X_ANALYSIS = ["INOX", "FX", "LX"] 
# --- КОНЕЦ НАСТРОЕК ---


# Вспомогательные константы для категоризации конфликтов
COATING_SUFFIXES: List[str] = ['ГЦ', 'СЦ', 'ЭЦ', 'Т']
# ДОБАВЛЕНО: Регулярное выражение для поиска толщины в конце артикула (например, 1.5, 0.8, 1,2)
THICKNESS_PATTERN: re.Pattern = re.compile(r"^(.*?)(?:[\s_-])?(\d[.,]\d\d?)(?:[\s-]|$)")

def _categorize_initial_conflict(ostec_arts: List[str]) -> Tuple[str, Dict]:
    """
    Категоризирует исходный конфликт по типу расхождения в артикулах OSTEC.
    Возвращает: (Категория, Доп. информация)
    """
    # ДОБАВЛЕНО: Проверка на конфликт по ПОКРЫТИЮ
    # Сначала проверяем на суффиксы, которые не являются числами
    non_numeric_suffixes = [s for s in COATING_SUFFIXES if not s.replace('.', '').isdigit()]
    # Затем на числовые (чтобы не путать с толщиной)
    numeric_suffixes = [s for s in COATING_SUFFIXES if s.replace('.', '').isdigit()]
    
    # Объединяем, чтобы более длинные суффиксы проверялись первыми (например, INOX до Т)
    sorted_suffixes = sorted(non_numeric_suffixes + numeric_suffixes, key=len, reverse=True)

    bases: Set[str] = set()
    found_suffixes: Set[str] = set()
    
    for art in ostec_arts:
        found = False
        for suffix in sorted_suffixes:
            # Ищем суффикс, который отделен или в конце строки
            if art.endswith(suffix):
                 base = art[:-len(suffix)].rstrip(' -_')
                 bases.add(base)
                 found_suffixes.add(suffix)
                 found = True
                 break # Нашли самый длинный подходящий суффикс
        if not found:
            bases.add(art) # Если суффикс не найден, базой является весь артикул

    if len(bases) == 1 and len(found_suffixes) > 1:
        return "ПОКРЫТИЕ", {"base": list(bases)[0], "suffixes": found_suffixes}

    # ДОБАВЛЕНО: Проверка на конфликт по ТОЛЩИНЕ
    bases = set()
    thicknesses = set()
    for art in ostec_arts:
        match = THICKNESS_PATTERN.match(art)
        if match:
            # Группа 1: база, Группа 2: толщина
            bases.add(match.group(1).rstrip(' -_'))
            thicknesses.add(match.group(2))
        else:
            bases.add(art) # Не соответствует паттерну толщины

    if len(bases) == 1 and len(thicknesses) > 1:
        return "ТОЛЩИНА", {"base": list(bases)[0]}

    # ДОБАВЛЕНО: Все остальные случаи
    return "ПРОЧИЙ", {}

if __name__ == "__main__":
    try:
        df = pd.read_excel(FILE_PATH, sheet_name=SHEET_NAME)
    except Exception as e:
        print(f"ОШИБКА: Не удалось прочитать Excel файл. {e}")
        exit()

    # === БЛОК 0: АНАЛИЗ ПУСТЫХ СТРОК И НАБОРА СИМВОЛОВ (ДОБАВЛЕНО) ===
    # 0.1 Анализ пустых строк и строк с пробелами
    all_competitor_articles = df[COMPETITOR_COL].fillna('') # Заменяем NaN на пустые строки
    empty_pattern = re.compile(r'^\s*$')
    empty_or_whitespace_count = sum(1 for art in all_competitor_articles if empty_pattern.match(str(art)))

    # 0.2 Сбор всех символов из НЕПУСТЫХ артикулов
    articles = set(df[COMPETITOR_COL].dropna().astype(str))
    all_chars_string = "".join(articles)
    char_counts = Counter(all_chars_string)
    
    # Разделяем символы на категории
    ru_upper = sorted([c for c in char_counts if 'А' <= c <= 'Я'])
    ru_lower = sorted([c for c in char_counts if 'а' <= c <= 'я'])
    en_upper = sorted([c for c in char_counts if 'A' <= c <= 'Z'])
    en_lower = sorted([c for c in char_counts if 'a' <= c <= 'z'])
    digits = sorted([c for c in char_counts if '0' <= c <= '9'])
    
    known_chars = set(ru_upper + ru_lower + en_upper + en_lower + digits)
    other_symbols = sorted([c for c in char_counts if c not in known_chars])

    # === БЛОК 1: СБОР ДАННЫХ ДЛЯ ОБЩЕГО АНАЛИЗА (без изменений) ===
    articles_with_lower_x_cyr = {a for a in articles if 'х' in a}
    cat_lower_cyr = {"dxd": set(), "d_sx_d": set(), "dx_sd": set(), "d_sx_sd": set(), "other": set()}
    p_dxd_lower_cyr = re.compile(r'\dх\d')
    p_d_sx_d_lower_cyr = re.compile(r'\d\s+х\d')
    p_dx_sd_lower_cyr = re.compile(r'\dх\s+\d')
    p_d_sx_sd_lower_cyr = re.compile(r'\d\s+х\s+\d')
    for article in articles_with_lower_x_cyr:
        if p_d_sx_sd_lower_cyr.search(article): cat_lower_cyr["d_sx_sd"].add(article)
        elif p_d_sx_d_lower_cyr.search(article): cat_lower_cyr["d_sx_d"].add(article)
        elif p_dx_sd_lower_cyr.search(article): cat_lower_cyr["dx_sd"].add(article)
        elif p_dxd_lower_cyr.search(article): cat_lower_cyr["dxd"].add(article)
        else: cat_lower_cyr["other"].add(article)
    articles_with_upper_x_cyr = {a for a in articles if 'Х' in a}
    cat_upper_cyr = {"DXD": set(), "D_SX_D": set(), "DX_SD": set(), "D_SX_SD": set(), "other": set()}
    p_DXD_upper_cyr = re.compile(r'\dХ\d')
    p_D_SX_D_upper_cyr = re.compile(r'\d\s+Х\d')
    p_DX_SD_upper_cyr = re.compile(r'\dХ\s+\d')
    p_D_SX_SD_upper_cyr = re.compile(r'\d\s+Х\s+\d')
    for article in articles_with_upper_x_cyr:
        if p_D_SX_SD_upper_cyr.search(article): cat_upper_cyr["D_SX_SD"].add(article)
        elif p_D_SX_D_upper_cyr.search(article): cat_upper_cyr["D_SX_D"].add(article)
        elif p_DX_SD_upper_cyr.search(article): cat_upper_cyr["DX_SD"].add(article)
        elif p_DXD_upper_cyr.search(article): cat_upper_cyr["DXD"].add(article)
        else: cat_upper_cyr["other"].add(article)
    articles_with_ts_cyr = {a for a in articles if 'ц' in a}
    articles_with_YXL = {a for a in articles if 'YXL' in a.upper()}
    articles_with_UXL = {a for a in articles if 'UXL' in a.upper()}
    separators_to_analyze = ['(', ')', ',', '-', '.', '/']
    separator_stats = {}
    for sep in separators_to_analyze:
        separator_stats[sep] = {a for a in articles if sep in a}
    internal_space_pattern = re.compile(r'\S\s+\S')
    separator_stats['внутренний пробел'] = {a for a in articles if internal_space_pattern.search(a.strip())}
    letters_to_find = {
        "Русская 'О'": 'О', "Русская 'о'": 'о', "Латинская 'O'": 'O', "Латинская 'o'": 'o',
        "Русская 'З'": 'З', "Русская 'з'": 'з', "Русская 'Ч'": 'Ч', "Русская 'ч'": 'ч',
        "Латинская 'l'": 'l', "Латинская 'I'": 'I', "Латинская 'i'": 'i', "Русская 'Б'": 'Б', "Русская 'б'": 'б'
    }
    letter_like_digit_stats_detailed = {name: {a for a in articles if char in a} for name, char in letters_to_find.items()}
    all_chars_str = "".join(articles)
    all_letters = {c for c in all_chars_str if c.isalpha()}
    analyzed_letters = set('хХц') | {c for c in letters_to_find.values()}
    remaining_letters = sorted(list(all_letters - analyzed_letters))
    remaining_letter_stats = {letter: {a for a in articles if letter in a} for letter in remaining_letters}

    # === БЛОК 2: СБОР ДАННЫХ ДЛЯ ГЛУБОКОЙ КАТЕГОРИЗАЦИИ 'X' (без изменений) ===
    articles_with_X_lat = {a for a in articles if 'X' in a}
    cat_standalone = {word: set() for word in STANDALONE_WORDS_FOR_X_ANALYSIS}
    cat_letter_X_letter = set()
    cat_digit_X_digit_nospaces = set()
    cat_digit_X_digit_spaces = set()
    cat_other_X_lat = set()
    p_letter_lat = re.compile(r'[a-zA-Z]X[a-zA-Z]')
    p_digit_spaces_lat = re.compile(r'(\d\s+X\d|\dX\s+\d|\d\s+X\s+\d)')
    p_digit_nospaces_lat = re.compile(r'\dX\d')
    for article in articles_with_X_lat:
        categorized = False
        for word in STANDALONE_WORDS_FOR_X_ANALYSIS:
            p_standalone = re.compile(r'(?<![a-zA-Z])' + word + r'(?![a-zA-Z])', re.IGNORECASE)
            if p_standalone.search(article):
                cat_standalone[word].add(article)
                categorized = True
        if categorized: continue
        if p_letter_lat.search(article): cat_letter_X_letter.add(article)
        elif p_digit_spaces_lat.search(article): cat_digit_X_digit_spaces.add(article)
        elif p_digit_nospaces_lat.search(article): cat_digit_X_digit_nospaces.add(article)
        else: cat_other_X_lat.add(article)

    # === БЛОК 3: АНАЛИЗ КАЧЕСТВА ДАННЫХ И ДУБЛИКАТОВ (ДОБАВЛЕНО) ===
    # 3.1 Поиск "(пусто)" в артикулах конкурентов
    empty_pattern = re.compile(r'^\s*\(\s*пусто\s*\)\s*$', re.IGNORECASE)
    competitor_empty_count = sum(1 for art in df[COMPETITOR_COL].dropna().astype(str) if empty_pattern.match(art))
    
    # 3.2 Поиск "нет наименования" в наименованиях OSTEC
    no_name_pattern = re.compile(r'^\s*нет\s+наименования\s*$', re.IGNORECASE)
    ostec_no_name_count = sum(1 for name in df[OSTEC_NAME_COL].dropna().astype(str) if no_name_pattern.match(name))
        
    # 3.3 Подсчет частоты для артикулов конкурентов
    competitor_list = df[COMPETITOR_COL].dropna().tolist()
    competitor_counts = Counter(competitor_list)
    competitor_duplicates = {k: v for k, v in competitor_counts.items() if v > 1}
    total_competitor_duplicates = sum(v - 1 for v in competitor_duplicates.values()) # ДОБАВЛЕНО

    # 3.4 Подсчет частоты для артикулов OSTEC
    ostec_list = df[OSTEC_COL].dropna().tolist()
    ostec_counts = Counter(ostec_list)
    ostec_duplicates = {k: v for k, v in ostec_counts.items() if v > 1}
    total_ostec_duplicates = sum(v - 1 for v in ostec_duplicates.values()) # ДОБАВЛЕНО

    # 3.5 Анализ полных дубликатов строк
    total_rows = len(df)
    unique_rows = len(df.drop_duplicates())
    full_duplicates_count = total_rows - unique_rows


    # --- Формирование и вывод отчета ---
    with open("master_analysis_report.txt", "w", encoding="utf-8") as f:
        f.write(f"--- Мастер-анализ артикулов из '{COMPETITOR_COL}' ---\n")

        # ВЫВОД БЛОКА 0 (Пустые строки и символы)
        f.write(f"\n\n{'='*25} АНАЛИЗ ПУСТЫХ ЗНАЧЕНИЙ И СИМВОЛОВ {'='*25}\n")
        f.write(f"\n--- Анализ пустых и содержащих только пробелы строк ---\n")
        f.write(f"Найдено строк, которые являются пустыми или содержат только пробелы: {empty_or_whitespace_count}\n")

        f.write(f"\n--- Все символы, встречающиеся в артикулах ---\n")
        f.write(f"Русские заглавные ({len(ru_upper)}): {' '.join(ru_upper)}\n")
        f.write(f"Русские строчные  ({len(ru_lower)}): {' '.join(ru_lower)}\n")
        f.write(f"Английские заглавные ({len(en_upper)}): {' '.join(en_upper)}\n")
        f.write(f"Английские строчные  ({len(en_lower)}): {' '.join(en_lower)}\n")
        f.write(f"Цифры ({len(digits)}): {' '.join(digits)}\n")
        f.write(f"Прочие символы ({len(other_symbols)}): [{' '.join(other_symbols)}]\n")
        
        f.write(f"\n\n{'='*25} ОБЩИЙ АНАЛИЗ СТРУКТУРЫ АРТИКУЛОВ {'='*25}\n") ## ИЗМЕНЕНО (переименован заголовок)
        f.write(f"Всего уникальных непустых артикулов: {len(articles)}\n")

        # ВЫВОД БЛОКА 1 (Общий анализ) - ВОССТАНОВЛЕНА ДЕТАЛИЗАЦИЯ
        f.write(f"\n\n{'='*25} ОБЩИЙ АНАЛИЗ СИМВОЛОВ {'='*25}\n")
        f.write(f"\n--- Анализ кириллических 'х' и 'Х' ---\n")
        f.write(f"\n{'='*20} Анализ строчной 'х' {'='*20}\n")
        f.write(f"Всего уникальных артикулов с 'х': {len(articles_with_lower_x_cyr)}\n")
        f.write(f"  - Паттерн '\\dх\\d': {len(cat_lower_cyr['dxd'])} шт.\n")
        f.write(f"  - Паттерн '\\d\\s+х\\d': {len(cat_lower_cyr['d_sx_d'])} шт.\n")
        f.write(f"  - Паттерн '\\dх\\s+\\d': {len(cat_lower_cyr['dx_sd'])} шт.\n")
        f.write(f"  - Паттерн '\\d\\s+х\\s+\\d': {len(cat_lower_cyr['d_sx_sd'])} шт.\n")
        f.write(f"  - Остальные случаи: {len(cat_lower_cyr['other'])} шт.\n")
        if cat_lower_cyr['other']:
             f.write("    Примеры 'остальных':\n")
             for ex in sorted(list(cat_lower_cyr['other']))[:10]: f.write(f"      {repr(ex)}\n")
        f.write(f"\n{'='*20} Анализ прописной 'Х' {'='*20}\n")
        f.write(f"Всего уникальных артикулов с 'Х': {len(articles_with_upper_x_cyr)}\n")
        f.write(f"  - Паттерн '\\dХ\\d': {len(cat_upper_cyr['DXD'])} шт.\n")
        f.write(f"  - Паттерн '\\d\\s+Х\\d': {len(cat_upper_cyr['D_SX_D'])} шт.\n")
        f.write(f"  - Паттерн '\\dХ\\s+\\d': {len(cat_upper_cyr['DX_SD'])} шт.\n")
        f.write(f"  - Паттерн '\\d\\s+Х\\s+\\d': {len(cat_upper_cyr['D_SX_SD'])} шт.\n")
        f.write(f"  - Остальные случаи: {len(cat_upper_cyr['other'])} шт.\n")
        if cat_upper_cyr['other']:
             f.write("    Примеры 'остальных':\n")
             for ex in sorted(list(cat_upper_cyr['other']))[:10]: f.write(f"      {repr(ex)}\n")
        
        f.write(f"\n--- Дополнительный анализ ---\n")
        f.write(f"Всего с 'ц': {len(articles_with_ts_cyr)}\n")
        if 0 < len(articles_with_ts_cyr) <=20:
             f.write("    Полный список:\n")
             for ex in sorted(list(articles_with_ts_cyr)): f.write(f"      {repr(ex)}\n")

        f.write(f"\n--- Анализ разделителей ---\n")
        for sep, found_articles in separator_stats.items():
            f.write(f"Символ '{sep}': {len(found_articles)} шт.")
            if 0 < len(found_articles) <= 20:
                f.write(" (Полный список):\n")
                for article in sorted(list(found_articles)): f.write(f"  - {repr(article)}\n")
            else:
                f.write(" (Примеры):\n")
                for article in sorted(list(found_articles))[:10]: f.write(f"  - {repr(article)}\n")
        
        f.write(f"\n--- Анализ букв, похожих на цифры ---\n")
        for name, found_set in letter_like_digit_stats_detailed.items():
             f.write(f"Буква {name}: {len(found_set)} шт.\n")
             if 0 < len(found_set) <= 20:
                f.write("    Полный список:\n")
                for article in sorted(list(found_set)): f.write(f"      {repr(article)}\n")
             elif len(found_set) > 20:
                f.write("    Примеры:\n")
                for article in sorted(list(found_set))[:10]: f.write(f"      {repr(article)}\n")

        # ВЫВОД БЛОКА "ОСТАЛЬНЫЕ БУКВЫ"
        f.write(f"\n\n{'='*25} СТАТИСТИКА ПО ОСТАЛЬНЫМ БУКВАМ {'='*25}\n")
        sorted_remaining = sorted(remaining_letter_stats.items(), key=lambda item: len(item[1]), reverse=True)
        
        frequent_letters = [letter for letter, found_set in sorted_remaining if len(found_set) > 30]
        f.write(f"\n--- Буквы, встречающиеся более чем в 30 артикулах ({len(frequent_letters)} шт.) ---\n")
        f.write(", ".join(frequent_letters) + "\n")
        
        f.write("\n--- Буквы, встречающиеся в 30 или менее артикулах ---\n")
        for letter, found_set in sorted_remaining:
            count = len(found_set)
            if 0 < count <= 30:
                clean_examples = [repr(a) for a in sorted(list(found_set))[:5]]
                f.write(f"\n==== Буква '{letter}': {count} шт. ====\n")
                f.write("  Примеры: " + ", ".join(clean_examples) + "\n")
                
        # ВЫВОД БЛОКА 2 (Глубокая категоризация латинской 'X')
        f.write(f"\n\n{'='*25} ГЛУБОКАЯ КАТЕГОРИЗАЦИЯ ЛАТИНСКОЙ 'X' {'='*25}\n")
        f.write(f"Всего уникальных артикулов с 'X': {len(articles_with_X_lat)}\n")
        
        f.write(f"\n--- Категория 1: Отдельные слова ---\n")
        for word, examples in cat_standalone.items():
            f.write(f"  Слово '{word}': {len(examples)} шт. (Примеры: {', '.join([repr(a) for a in sorted(list(examples))[:5]])})\n")

        f.write(f"\n--- Категория 2: Буква-X-Буква (прочие) ---\n")
        f.write(f"  Количество: {len(cat_letter_X_letter)} шт.\n")
        if cat_letter_X_letter:
            clean_examples = [repr(a) for a in sorted(list(cat_letter_X_letter))]
            f.write(f"  Примеры: {', '.join(clean_examples)}\n")
            
        f.write(f"\n--- Категория 3: Умножение ---\n")
        f.write(f"  3.1 С пробелами: {len(cat_digit_X_digit_spaces)} шт.\n")
        f.write(f"  3.2 Без пробелов: {len(cat_digit_X_digit_nospaces)} шт.\n")
        
        f.write(f"\n--- Категория 4: ВСЕ ОСТАЛЬНОЕ ---\n")
        f.write(f"  Количество: {len(cat_other_X_lat)} шт.\n")
        if cat_other_X_lat:
            clean_examples = [repr(a) for a in sorted(list(cat_other_X_lat))]
            f.write(f"  Примеры: {', '.join(clean_examples)}\n")
        
        # ВЫВОД БЛОКА 3 (АНАЛИЗ КАЧЕСТВА ДАННЫХ)
        f.write(f"\n\n{'='*25} АНАЛИЗ КАЧЕСТВА ДАННЫХ И ДУБЛИКАТОВ {'='*25}\n")
        f.write(f"\n--- Поиск пустых значений ---\n")
        f.write(f"Найдено {competitor_empty_count} строк со значением '(пусто)' в столбце '{COMPETITOR_COL}'.\n")
        f.write(f"Найдено {ostec_no_name_count} строк со значением 'нет наименования' в столбце '{OSTEC_NAME_COL}'.\n")
        
        f.write(f"\n--- Анализ дубликатов (по точному соответствию) ---\n")
        f.write(f"Всего записей в '{COMPETITOR_COL}': {len(competitor_list)}, из них уникальных: {len(competitor_counts)}\n") ## ДОБАВЛЕНО
        f.write(f"Найдено {total_competitor_duplicates} дублирующихся записей (всего, не уник.).\n") ## ДОБАВЛЕНО
        f.write(f"\nТоп-30 дублей в '{COMPETITOR_COL}' ({len(competitor_duplicates)} уник. дублирующихся):\n") ## ИЗМЕНЕНО
        
        top_30_competitor = sorted(competitor_duplicates.items(), key=lambda item: item[1], reverse=True)[:30]
        for article, count in top_30_competitor:
            f.write(f"  - Артикул {repr(article)}: {count} раз\n")
            
        f.write(f"\nВсего записей в '{OSTEC_COL}': {len(ostec_list)}, из них уникальных: {len(ostec_counts)}\n") ## ДОБАВЛЕНО
        f.write(f"Найдено {total_ostec_duplicates} дублирующихся записей (всего, не уник.).\n") ## ДОБАВЛЕНО
        f.write(f"\nТоп-30 дублей в '{OSTEC_COL}' ({len(ostec_duplicates)} уник. дублирующихся):\n") ## ИЗМЕНЕНО
        
        top_30_ostec = sorted(ostec_duplicates.items(), key=lambda item: item[1], reverse=True)[:30]
        for article, count in top_30_ostec:
            f.write(f"  - Артикул {repr(article)}: {count} раз\n")

        # Дополнение к блоку 3
        f.write(f"\n--- Анализ полных дубликатов строк ---\n")
        f.write(f"Всего строк в файле: {total_rows}\n")
        f.write(f"Уникальных строк: {unique_rows}\n")
        f.write(f"Найдено полностью дублирующихся строк (можно удалить): {full_duplicates_count}\n")

    # --- Вывод в консоль ---
    with open("master_analysis_report.txt", "r", encoding="utf-8") as f:
        print(f.read())
        
    print("\nАнализ завершен. Отчет сохранен в файле 'master_analysis_report.txt'")


    ################# ДИАГНОСТИЧЕСКИЙ БЛОК #################
    print("\n\n" + "="*25 + " ДИАГНОСТИКА ЛОГИЧЕСКИХ ДУБЛИКАТОВ " + "="*25)

    # --- ЭТАП 1: Предварительная фильтрация, как в db_cleaner.py ---
    print("Выполнение предварительной фильтрации данных...")
    df_filtered = df.copy()
    df_filtered.drop_duplicates(inplace=True)
    no_name_pattern = re.compile(r'^\s*нет\s+наименования\s*$', re.IGNORECASE)
    mask_no_name = ~df_filtered[OSTEC_NAME_COL].astype(str).str.match(no_name_pattern, na=False)
    df_filtered = df_filtered[mask_no_name]
    empty_patterns = re.compile(r'^\s*(\(ПУСТО\)|НЕТ|0|АртикулS?|nan)\s*$|^$', re.IGNORECASE)
    series_to_check = df_filtered[COMPETITOR_COL].astype(str)
    mask_empty_arts = ~series_to_check.str.match(empty_patterns)
    df_filtered = df_filtered[mask_empty_arts]
    print(f"После фильтрации для анализа осталось {len(df_filtered)} строк.")

    # Приводим ключевые колонки к строковому типу для анализа
    df_diag = df_filtered[[COMPETITOR_COL, OSTEC_COL]].copy()
    df_diag[COMPETITOR_COL] = df_diag[COMPETITOR_COL].astype(str)
    df_diag[OSTEC_COL] = df_diag[OSTEC_COL].astype(str)

    # --- ЭТАП 2: Сбор и категоризация конфликтов ---
    print("Сбор и категоризация конфликтов...")
    # ДОБАВЛЕНО: Структуры для хранения сгруппированных данных
    initial_conflicts_by_category = {"ПОКРЫТИЕ": [], "ТОЛЩИНА": [], "ПРОЧИЙ": []}
    normalization_conflicts = []
    conflicting_articles_set = set()
    all_detected_coating_suffixes = set()

    # --- Поиск исходных конфликтов (Блок 1) ---
    grouped_before = df_diag.groupby(COMPETITOR_COL)

    # Инициализация нормализатора заранее, чтобы не создавать его в цикле
    config = AppConfig()
    normalizer = ArticleNormalizer(config)

    for name, group in grouped_before:
        unique_ostec_arts = sorted(group[OSTEC_COL].unique())
        if len(unique_ostec_arts) > 1:
            conflicting_articles_set.add(name)
            category, details = _categorize_initial_conflict(unique_ostec_arts)
            
            if category == "ПОКРЫТИЕ":
                all_detected_coating_suffixes.update(details.get('suffixes', []))

            # Выполняем нормализацию для артикула
            normalized_art, _ = normalizer.normalize(name)

            # Сохраняем информацию о конфликте в соответствующую категорию
            initial_conflicts_by_category[category].append({
                'competitor_art': name,
                'normalized_art': normalized_art,
                'ostec_arts': unique_ostec_arts,
                'details': details
            })

    # --- Поиск конфликтов нормализации (Блок 2) ---
    print("Анализ конфликтов, созданных в процессе нормализации...")
    df_diag['normalized'] = df_diag[COMPETITOR_COL].apply(lambda x: normalizer.normalize(x)[0])
    
    grouped_after = df_diag.groupby('normalized')
    for name, group in grouped_after:
        if len(group[COMPETITOR_COL].unique()) > 1:
            is_initial_conflict = any(art in conflicting_articles_set for art in group[COMPETITOR_COL].unique())
            if is_initial_conflict:
                continue
            
            if len(group[OSTEC_COL].unique()) > 1:
                normalization_conflicts.append({
                    'normalized_art': name,
                    'source_arts': sorted(group[COMPETITOR_COL].unique()),
                    'ostec_arts': sorted(group[OSTEC_COL].unique()),
                    'group_data': group # Сохраняем для детального отчета
                })

    # --- ЭТАП 3: Формирование отчетов ---
    print("Формирование отчетов...")
    excel_conflict_data = []

    with open("conflicts_report.txt", "w", encoding="utf-8") as f_conflict:
        # --- Сводная статистика в начале файла ---
        f_conflict.write("="*20 + " СВОДНАЯ СТАТИСТИКА ПО КОНФЛИКТАМ " + "="*20 + "\n\n")
        f_conflict.write(f"ИСХОДНЫЙ (ПОКРЫТИЕ): {len(initial_conflicts_by_category['ПОКРЫТИЕ'])} шт.\n")
        f_conflict.write(f"ИСХОДНЫЙ (ТОЛЩИНА): {len(initial_conflicts_by_category['ТОЛЩИНА'])} шт.\n")
        f_conflict.write(f"ИСХОДНЫЙ (ПРОЧИЙ): {len(initial_conflicts_by_category['ПРОЧИЙ'])} шт.\n")
        f_conflict.write(f"КОНФЛИКТ НОРМАЛИЗАЦИИ: {len(normalization_conflicts)} шт.\n")
        f_conflict.write(f"\nОбнаруженные типы покрытий для анализа: {', '.join(COATING_SUFFIXES)}\n")
        f_conflict.write(f"Всего обнаружено вариантов покрытий в конфликтах: {', '.join(sorted(list(all_detected_coating_suffixes)))}\n\n")

        # --- Детальный отчет по категориям ---
        for category, conflicts in initial_conflicts_by_category.items():
            if not conflicts: continue
            f_conflict.write("\n" + "="*20 + f" БЛОК: ИСХОДНЫЙ ({category}) " + "="*20 + "\n")
            for i, conflict in enumerate(conflicts, 1):
                conflict_type_str = f"ИСХОДНЫЙ ({category}) #{i}"
                excel_conflict_data.append({
                    'Тип и номер конфликта': conflict_type_str,
                    'Артикул конкурента (исходный)': conflict['competitor_art'],
                    'Артикул конкурента (нормализованный)': conflict['normalized_art'],
                    'Артикулы OSTEC': '\n'.join(conflict['ostec_arts'])
                })
                f_conflict.write(f"\n--- {conflict_type_str} ---\n")
                if category == "ПОКРЫТИЕ":
                    f_conflict.write(f"Общая база: '{conflict['details'].get('base')}' | Покрытия: {', '.join(sorted(conflict['details'].get('suffixes', [])))}\n")
                elif category == "ТОЛЩИНА":
                    f_conflict.write(f"Общая база: '{conflict['details'].get('base')}'\n")
                f_conflict.write(f"Артикул конкурента: {repr(conflict['competitor_art'])}\n")
                f_conflict.write(f"Ссылается на: {', '.join(repr(art) for art in conflict['ostec_arts'])}\n")

        if normalization_conflicts:
            f_conflict.write("\n" + "="*20 + " БЛОК: КОНФЛИКТЫ НОРМАЛИЗАЦИИ " + "="*20 + "\n")
            for i, conflict in enumerate(normalization_conflicts, 1):
                conflict_type_str = f"КОНФЛИКТ НОРМАЛИЗАЦИИ #{i}"
                excel_conflict_data.append({
                    'Тип и номер конфликта': conflict_type_str,
                    'Артикул конкурента (исходный)': '\n'.join(conflict['source_arts']),
                    'Артикул конкурента (нормализованный)': conflict['normalized_art'],
                    'Артикулы OSTEC': '\n'.join(conflict['ostec_arts'])
                })
                f_conflict.write(f"\n--- {conflict_type_str} ---\n")
                f_conflict.write(f"Нормализованный вид: '{conflict['normalized_art']}'\n")
                for ostec_art in conflict['ostec_arts']:
                    source_arts = conflict['group_data'][conflict['group_data'][OSTEC_COL] == ostec_art][COMPETITOR_COL].unique()
                    f_conflict.write(f"  -> на {repr(ostec_art)} через: {', '.join(repr(s) for s in sorted(source_arts))}\n")

    # --- Сохранение Excel ---
    if excel_conflict_data:
        print("\nСохранение отчета по конфликтам в 'conflicts_report.xlsx'...")
        try:
            df_conflicts = pd.DataFrame(excel_conflict_data)
            df_conflicts.to_excel("conflicts_report.xlsx", index=False)
            print("Отчет по конфликтам успешно сохранен.")
        except Exception as e:
            print(f"ОШИБКА: Не удалось сохранить Excel файл с конфликтами. {e}")
    else:
        print("\nКонфликтов для сохранения в Excel не найдено.")

    # --- Итоговый вывод в консоль ---
    total_initial = sum(len(v) for v in initial_conflicts_by_category.values())
    total_normalization = len(normalization_conflicts)
    print(f"\nАнализ завершен. Найдено {total_initial} исходных конфликтов и {total_normalization} конфликтов нормализации.")
    print(f"  - Исходные по покрытию: {len(initial_conflicts_by_category['ПОКРЫТИЕ'])}")
    print(f"  - Исходные по толщине: {len(initial_conflicts_by_category['ТОЛЩИНА'])}")
    print(f"  - Исходные прочие: {len(initial_conflicts_by_category['ПРОЧИЙ'])}")
    print("Подробности в файлах 'conflicts_report.txt' и 'conflicts_report.xlsx'.")
    # ################# КОНЕЦ ДИАГНОСТИЧЕСКОГО БЛОКА #################