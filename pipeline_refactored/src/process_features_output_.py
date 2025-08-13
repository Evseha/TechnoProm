# process_features_output_.py - Класс для обработки данных из JSON-файла, фильтрации по типу товара

import pandas as pd

# Импортируем AppLogger для передачи его в конструктор
from .config_ import AppConfig
from .app_logger_ import AppLogger
from .utils import Utils

class DataProcessor:
    """
    Класс для обработки данных из JSON-файла, фильтрации по типу товара
    и извлечения списка релевантных характеристик.
    Предназначен для использования в качестве подключаемого сервиса.
    """
    def __init__(self, config: AppConfig, logger: AppLogger, db: dict):
        self.config = config
        self.logger = logger
        self.df_full = db.get('df_full') ## ДОБАВЛЕНО

    def get_features_list(self, product_type: str) -> list[str]:
        """
        Фильтрует DataFrame по типу продукта, выбирает столбцы с ненулевыми значениями
        и возвращает список названий этих столбцов.
        """
        self.logger.info(f"Начинаем определение списка характеристик для типа: '{product_type}'.")

        ### df = self._load_json_to_dataframe(output_json_filepath) # ТЕПЕРЬ ДФ передаем в словаре
        if self.df_full.empty:
            self.logger.warning("DataFrame для определения характеристик пуст.")
            return []

        if 'тип изделия' not in self.df_full.columns:
            self.logger.error(f"Ошибка: Столбец 'тип изделия' не найден в DataFrame. Доступные столбцы: {df.columns.tolist()}")
            return []

        df_filtered = self.df_full[self.df_full['тип изделия'] == product_type].copy()
        if df_filtered.empty:
            self.logger.warning(f"Не найдено строк для типа изделия: '{product_type}' в исходном DataFrame. list_of_features будет пустым.")
            return []

        self.logger.info(f"df_filtered создан: {len(df_filtered)} строк после фильтрации по типу изделия '{product_type}'.")
        
        # Определяем столбцы, которые должны быть исключены из списка "фич"
        # Это все столбцы, которые есть в исходном JSON, но не являются извлекаемыми характеристиками.
        # Например, 'артикул товара', 'наименование товара', 'тип изделия'
        list_of_features = []
        fixed_columns = ['артикул товара', 'наименование товара']
        
        # Создаем список потенциальных столбцов-фич, исключая фиксированные
        feature_columns = [col for col in df_filtered.columns if col not in fixed_columns]

        for col in feature_columns: ## ИЗМЕНЕНО (Utils)
            if not Utils.is_column_empty_like(df_filtered, col):
                list_of_features.append(col)
        
        self.logger.info(f"Найденные характеристики для типа '{product_type}': {list_of_features}")
        return list_of_features