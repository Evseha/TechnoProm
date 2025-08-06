# process_features_output.py - Класс для обработки данных из JSON-файла, фильтрации по типу товара

import pandas as pd
import json
import os
import sys # Добавлено для AppLogger

# Импортируем AppLogger для передачи его в конструктор
from all.Technoprom.pipeline_refactored.app_logger_ import AppLogger
from src.utils import Utils ## ДОБАВЛЕНО

class DataProcessor:
    """
    Класс для обработки данных из JSON-файла, фильтрации по типу товара
    и извлечения списка релевантных характеристик.
    Предназначен для использования в качестве подключаемого сервиса.
    """
    def __init__(self, logger: AppLogger, db: dict):
        self.logger = logger # Получаем логгер из оркестратора
        self.df_full = db.get('full_db') ## ДОБАВЛЕНО

###    def _load_json_to_dataframe(self, output_json_filepath: str) -> pd.DataFrame:
###        """Загружает данные из указанного JSON-файла в Pandas DataFrame."""
###        if not os.path.exists(output_json_filepath):
###            self.logger.error(f"Ошибка: Файл '{output_json_filepath}' не найден. Невозможно загрузить данные для характеристик.")
###            return pd.DataFrame()
###        try:
###            df = pd.read_json(output_json_filepath)
###            self.logger.info(f"Загружен DataFrame из '{output_json_filepath}' с {len(df)} строками и {len(df.columns)} столбцами.")
###            return df
###        except json.JSONDecodeError as e:
###            self.logger.error(f"Ошибка декодирования JSON в файле '{output_json_filepath}': {e}")
###            return pd.DataFrame()
###        except Exception as e:
###            self.logger.error(f"Ошибка при загрузке DataFrame из '{output_json_filepath}': {e}")
###            return pd.DataFrame()

    def get_features_list(self, product_type: str) -> list[str]:
###        """
###        Обрабатывает данные для получения списка характеристик:
###        1. Загружает output_json_filepath в DataFrame.
###        2. Фильтрует DataFrame по product_type.
###        3. Выбирает столбцы с ненулевыми значениями.
###        4. Возвращает список названий этих столбцов.
###        """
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

###            # Проверяем, есть ли хотя бы одно не-NaN значение в столбце
###            s_lower_stripped = df_filtered[col].astype(str).str.strip().str.lower() ## ДОБАВЛЕНА
###            
###            # Определяем маску для значений, которые считаются "пустыми" или "null-подобными" ## ДОБАВЛЕНА
###            is_empty_or_null_like = (s_lower_stripped == '') | \
###                                    (s_lower_stripped == 'null') | \
###                                    (s_lower_stripped == 'nan') | \
###                                    (s_lower_stripped == 'none') ## ДОБАВЛЕНА
###            
###            # Если есть хотя бы одно значение, которое НЕ является пустым/null-подобным
###            if (~is_empty_or_null_like).any(): 
###            #if df_filtered[col].notna().any():
###                list_of_features.append(col)
        
        self.logger.info(f"Найденные характеристики для типа '{product_type}': {list_of_features}")
        return list_of_features