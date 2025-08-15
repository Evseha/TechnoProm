# db_cleaner.py

import pandas as pd
import os
from datetime import datetime

# Импортируем общие и новые компоненты
from src.config_ import AppConfig
from src.app_logger_ import AppLogger
from src.article_normalizer import ArticleNormalizer

class CleaningStats:
    """Класс для сбора статистики по процессу очистки."""
    def __init__(self):
        self.initial_rows = 0
        self.rows_after_cleaning = 0
        self.full_duplicates_removed = 0
        self.no_name_entries_removed = 0
        self.logic_duplicates_removed = 0
        self.empty_articles_removed = 0
        
    def report(self, logger: AppLogger):
        """Формирует и выводит в лог итоговый отчет по статистике."""
        logger.info("--- СТАТИСТИКА ОЧИСТКИ ---")
        logger.info(f"Исходное количество строк: {self.initial_rows}")
        logger.info(f"Удалено полностью дублирующихся строк: {self.full_duplicates_removed}")
        logger.info(f"Удалено строк с 'нет наименования': {self.no_name_entries_removed}")
        logger.info(f"Удалено строк с пустыми/мусорными артикулами (до нормализации): {self.empty_articles_removed}")
        logger.info(f"Удалено логических дубликатов (после нормализации): {self.logic_duplicates_removed}")
        total_removed = self.initial_rows - self.rows_after_cleaning
        logger.info(f"Всего удалено строк: {total_removed}")
        logger.info(f"Итоговое количество строк: {self.rows_after_cleaning}")
        logger.info("--------------------------")

class DatabaseCleaner:
    """Сервис для очистки и нормализации таблицы сопоставлений артикулов."""
    def __init__(self):
        self.config = AppConfig()
        self.logger = AppLogger(self.config.DB_CLEANER_LOG_FILE)
        self.competitor_col = self.config.COMPETITOR_ARTICLE_COL
        self.ostec_name_col = self.config.OSTEC_NAME_COL
        self.original_competitor_col = f"{self.competitor_col} (исходный)"
        self.changes_col = "Изменения"
        self.stats = CleaningStats()
        self.normalizer = ArticleNormalizer(self.config, self.logger)

    def normalize_article(self, article: str) -> tuple[str, str]:
        """
        Нормализует одиночный артикул и возвращает результат с описанием изменений.
        Метод для использования во внешних частях программы.

        Args:
            article (str): Входной артикул.

        Returns:
            tuple[str, str]: Кортеж из (нормализованный артикул, строка с описанием изменений).
        """
        if not isinstance(article, str):
            return "", ""
            
        norm_art, changes_list = self.normalizer.normalize(article)
        changes_str = '\n'.join(changes_list)
        return norm_art, changes_str
    
    def run_cleaning_pipeline(self):
        """Запускает полный конвейер очистки данных."""
        input_file = self.config.MATCHING_TABLE_INPUT
        self.logger.info(f"--- Начало очистки файла: {input_file} ---")
        
        try:
            df = pd.read_excel(input_file, sheet_name=self.config.MATCHING_EXCEL_SHEET_NAME)
            # Сохраняем исходные артикулы до любых манипуляций
            df['original_article_temp'] = df[self.competitor_col].copy()

            self.stats.initial_rows = len(df)
            self.logger.info(f"Файл успешно прочитан. Исходное количество строк: {self.stats.initial_rows}")
        except Exception as e:
            self.logger.critical(f"Не удалось прочитать Excel файл. {e}")
            return

        # Шаг 1: Удаляем полные дубликаты
        initial_rows = len(df)
        df = df.drop_duplicates()
        self.stats.full_duplicates_removed = initial_rows - len(df)
        self.logger.info(f"[Шаг 1] Удалено {self.stats.full_duplicates_removed} полностью дублирующихся строк.")
        
        # Шаг 2: Удаляем строки с "нет наименования"
        initial_rows = len(df)
        no_name_pattern = r'^\s*нет\s+наименования\s*$'
        mask = ~df[self.ostec_name_col].astype(str).str.match(no_name_pattern, case=False, na=False)
        df = df[mask].copy()
        self.stats.no_name_entries_removed = initial_rows - len(df)
        self.logger.info(f"[Шаг 2] Удалено {self.stats.no_name_entries_removed} строк с 'нет наименования'.")

        # Шаг 3: Удаляем строки с мусорными/пустыми артикулами ДО нормализации
        initial_rows = len(df)
        empty_patterns = r'^\s*(\(ПУСТО\)|НЕТ|0|АртикулS?|ГОСТ\s*\d+-\d+\s*\/?\s*(?:ГОСТ\s*\d+-\d+)?|ТКN\s*Струбцина\s*Код\s*\d+)\s*$|^$'

        ### series_to_check = df[self.competitor_col].fillna('').astype(str)
        ### mask = ~series_to_check.str.match(empty_patterns, case=False)
        mask = ~df[self.competitor_col].astype(str).str.match(empty_patterns, case=False, na=True)
        df = df[mask].copy()
        self.stats.empty_articles_removed = initial_rows - len(df)
        self.logger.info(f"[Шаг 3] Удалено {self.stats.empty_articles_removed} строк с пустыми/мусорными артикулами.")

        # Шаг 4: Применяем нормализацию ко всему столбцу
        self.logger.info(f"[Шаг 4] Запуск пакетной нормализации для столбца '{self.competitor_col}'...")
        # Применяем новую функцию нормализации, которая возвращает и результат, и изменения
        #norm_results = df[self.competitor_col].astype(str).apply(self.normalizer.normalize)
        norm_results = df[self.competitor_col].astype(str).apply(self.normalize_article)
        ### norm_results = df[self.competitor_col].apply(self.normalize_article)
        df['normalized_article'] = norm_results.str[0]
        df['changes_summary'] = norm_results.str[1]
        self.logger.info("Пакетная нормализация завершена.")
        
        # Шаг 5: Удаляем логические дубликаты по нормализованному столбцу
        initial_rows = len(df)
        df = df.drop_duplicates(subset=['normalized_article'], keep='first').copy()
        self.stats.logic_duplicates_removed = initial_rows - len(df)
        self.logger.info(f"[Шаг 5] Удалено {self.stats.logic_duplicates_removed} логических дубликатов.")

        # Шаг 6: Формируем финальный DataFrame с новыми колонками
        self.logger.info("[Шаг 6] Формирование итоговой таблицы с отслеживанием изменений.")
        df[self.competitor_col] = df['normalized_article']
        df[self.original_competitor_col] = df['original_article_temp']
        df[self.changes_col] = df['changes_summary']

        # Проверка на наличие изменений через колонку 'Изменения'
        no_change_mask = df[self.changes_col] == ""
        df.loc[no_change_mask, self.original_competitor_col] = ""
        
        # Определяем итоговый порядок колонок
        original_cols = [c for c in df.columns if c not in [self.original_competitor_col, self.changes_col, 'normalized_article', 'original_article_temp', 'changes_summary']]

        # Вставляем новые колонки после столбца с артикулом конкурента
        try:
            competitor_col_index = original_cols.index(self.competitor_col)
            final_cols_order = (original_cols[:competitor_col_index+1] +
                                [self.original_competitor_col, self.changes_col] +
                                original_cols[competitor_col_index+1:])
            df = df[final_cols_order]
        except ValueError:
            # Если вдруг основной колонки нет, просто добавляем в конец
            self.logger.warning(f"Не удалось найти колонку '{self.competitor_col}' для вставки. Новые колонки будут добавлены в конец.")
            df = df.drop(columns=['normalized_article', 'original_article_temp', 'changes_summary'])
        
        self.stats.rows_after_cleaning = len(df)
        self.logger.info(f"--- Очистка завершена. Итоговое количество строк: {len(df)} ---")
        self.stats.report(self.logger)
        
        self._save_with_backup(df, input_file)

    def _save_with_backup(self, df: pd.DataFrame, file_path: str):
        """Сохраняет DataFrame, создавая бэкап оригинального файла."""
        try:
            timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
            path_without_ext, extension = os.path.splitext(file_path)
            extension = extension.lstrip('.')
            backup_file = self.config.BACKUP_FILENAME_TEMPLATE.format(
                original_path=path_without_ext,
                timestamp=timestamp,
                extension=extension
            )

            if os.path.exists(file_path):
                os.rename(file_path, backup_file)
                self.logger.info(f"Создан бэкап оригинального файла: '{backup_file}'")

            df.to_excel(file_path, sheet_name=self.config.MATCHING_EXCEL_SHEET_NAME, index=False)
            self.logger.info(f"Очищенные данные успешно сохранены в файл: '{file_path}'")
        except Exception as e:
            self.logger.critical(f"Не удалось сохранить результат. Ошибка: {e}")

if __name__ == "__main__":
    cleaner = DatabaseCleaner()
    cleaner.run_cleaning_pipeline()

    # Пример использования нового метода для отдельного артикула
    print("\n--- Пример работы нормализатора для отдельного артикула ---")
    test_article = " BSI,1000/100 х2000 (или аналог)"
    normalized, changes = cleaner.normalize_article(test_article)
    print(f"Исходный артикул: '{test_article}'")
    print(f"Нормализованный:  '{normalized}'")
    print(f"Изменения:        '{changes}'")
    print("---------------------------------------------------------")