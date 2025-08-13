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
        self.stats = CleaningStats()
        self.normalizer = ArticleNormalizer(self.config, self.logger)

    def run_cleaning_pipeline(self):
        """Запускает полный конвейер очистки данных."""
        input_file = self.config.MATCHING_TABLE_INPUT
        self.logger.info(f"--- Начало очистки файла: {input_file} ---")
        
        try:
            df = pd.read_excel(input_file, sheet_name=self.config.MATCHING_EXCEL_SHEET_NAME)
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
        empty_patterns = r'^\s*(\(ПУСТО\)|НЕТ|0)\s*$|^$'
        mask = ~df[self.competitor_col].astype(str).str.match(empty_patterns, case=False, na=True)
        df = df[mask].copy()
        self.stats.empty_articles_removed = initial_rows - len(df)
        self.logger.info(f"[Шаг 3] Удалено {self.stats.empty_articles_removed} строк с пустыми/мусорными артикулами.")

        # Шаг 4: Применяем нормализацию ко всему столбцу
        self.logger.info(f"[Шаг 4] Запуск пакетной нормализации для столбца '{self.competitor_col}'...")
        df['normalized_article'] = df[self.competitor_col].astype(str).apply(self.normalizer.normalize)
        self.logger.info("Пакетная нормализация завершена.")
        
        
        # Шаг 5: Удаляем логические дубликаты по нормализованному столбцу
        initial_rows = len(df)
        df = df.drop_duplicates(subset=['normalized_article'], keep='first') ## ИЗМЕНЕНО
        self.stats.logic_duplicates_removed = initial_rows - len(df)
        self.logger.info(f"[Шаг 5] Удалено {self.stats.logic_duplicates_removed} логических дубликатов.")

        # Шаг 6: Заменяем исходный столбец на очищенный и удаляем временный
        df[self.competitor_col] = df['normalized_article']
        df = df.drop(columns=['normalized_article']) ## ИЗМЕНЕНО
        self.logger.info("[Шаг 6] Исходный столбец обновлен очищенными данными.")

        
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