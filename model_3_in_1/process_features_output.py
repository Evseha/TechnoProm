# process_features_output.py - Класс для обработки данных из JSON-файла, фильтрации по типу товара

import pandas as pd
import json
import os
import sys # Добавлено для AppLogger

# Импортируем AppLogger для передачи его в конструктор
from app_logger import AppLogger

class DataProcessor:
    """
    Класс для обработки данных из JSON-файла, фильтрации по типу товара
    и извлечения списка релевантных характеристик.
    Предназначен для использования в качестве подключаемого сервиса.
    """
    def __init__(self, logger: AppLogger):
        self.logger = logger # Получаем логгер из оркестратора

    def _load_json_to_dataframe(self, output_json_filepath: str) -> pd.DataFrame:
        """Загружает данные из указанного JSON-файла в Pandas DataFrame."""
        if not os.path.exists(output_json_filepath):
            self.logger.error(f"Ошибка: Файл '{output_json_filepath}' не найден. Невозможно загрузить данные для характеристик.")
            return pd.DataFrame()
        try:
            df = pd.read_json(output_json_filepath)
            self.logger.info(f"Загружен DataFrame из '{output_json_filepath}' с {len(df)} строками и {len(df.columns)} столбцами.")
            return df
        except json.JSONDecodeError as e:
            self.logger.error(f"Ошибка декодирования JSON в файле '{output_json_filepath}': {e}")
            return pd.DataFrame()
        except Exception as e:
            self.logger.error(f"Ошибка при загрузке DataFrame из '{output_json_filepath}': {e}")
            return pd.DataFrame()

    def get_features_list(self, output_json_filepath: str, product_type: str) -> list[str]:
        """
        Обрабатывает данные для получения списка характеристик:
        1. Загружает output_json_filepath в DataFrame.
        2. Фильтрует DataFrame по product_type.
        3. Выбирает столбцы с ненулевыми значениями.
        4. Возвращает список названий этих столбцов.
        """
        self.logger.info(f"Начинаем определение списка характеристик для типа: '{product_type}'.")
        list_of_features = []
        full_list_of_features = []

        df = self._load_json_to_dataframe(output_json_filepath)
        if df.empty:
            self.logger.warning("DataFrame для определения характеристик пуст.")
            return list_of_features

        if 'тип изделия' not in df.columns:
            self.logger.error(f"Ошибка: Столбец 'тип изделия' не найден в DataFrame. Доступные столбцы: {df.columns.tolist()}")
            return list_of_features

        df_filtered = df[df['тип изделия'] == product_type].copy()
        if df_filtered.empty:
            self.logger.warning(f"Не найдено строк для типа изделия: '{product_type}' в исходном DataFrame. list_of_features будет пустым.")
            return list_of_features

        self.logger.info(f"df_filtered создан: {len(df_filtered)} строк после фильтрации по типу изделия '{product_type}'.")
        
        # Определяем столбцы, которые должны быть исключены из списка "фич"
        # Это все столбцы, которые есть в исходном JSON, но не являются извлекаемыми характеристиками.
        # Например, 'артикул товара', 'наименование товара', 'тип изделия'
        fixed_columns = ['артикул товара', 'наименование товара']
        
        # Создаем список потенциальных столбцов-фич, исключая фиксированные
        feature_columns = [col for col in df_filtered.columns if col not in fixed_columns]

        ##############################################################
        # Определяем общее количество строк в отфильтрованном DataFrame
        # Это нужно для расчета процента заполнения
        total_rows_in_filtered_df = len(df_filtered)
        sparsely_filled_columns_info = {}
        ##############################################################

        for col in feature_columns:
            # Проверяем, есть ли хотя бы одно не-NaN значение в столбце
            # Улучшенная проверка: теперь исключаем также строки 'null', пустые строки и строки из пробелов. ## ДОБАВЛЕНА
            # Преобразуем колонку в строки, убираем пробелы и приводим к нижнему регистру для унификации. ## ДОБАВЛЕНА
            

            s_lower_stripped = df_filtered[col].astype(str).str.strip().str.lower() ## ДОБАВЛЕНА
            
            # Определяем маску для значений, которые считаются "пустыми" или "null-подобными" ## ДОБАВЛЕНА
            is_empty_or_null_like = (s_lower_stripped == '') | \
                                    (s_lower_stripped == 'null') | \
                                    (s_lower_stripped == 'nan') | \
                                    (s_lower_stripped == 'none') ## ДОБАВЛЕНА
            
            # Если есть хотя бы одно значение, которое НЕ является пустым/null-подобным
            if (~is_empty_or_null_like).any(): ## ИЗМЕНЕНА
            ### if df_filtered[col].notna().any():  ## УДАЛЕНА
                # Расчеты для заполненности колонки ## ДОБАВЛЕНА
                non_na_count = (~is_empty_or_null_like).sum() ## ИЗМЕНЕНА
                fill_percentage = (non_na_count / total_rows_in_filtered_df) * 100 if total_rows_in_filtered_df > 0 else 0.0 ## ДОБАВЛЕНА

                list_of_features.append(col)
                full_list_of_features.append({ ## ДОБАВЛЕНА
                    'name': col, ## ДОБАВЛЕНА
                    'filled_rows': non_na_count, ## ДОБАВЛЕНА
                    'fill_percentage': fill_percentage ## ДОБАВЛЕНА
                }) ## ДОБАВЛЕНА
        ##############################################################
                # --- НОВЫЙ КОД ДЛЯ ПРОВЕРКИ ЗАПОЛНЕННОСТИ ---
                limit_percentage = 20.0
                if fill_percentage < limit_percentage:
                    # Получаем индексы строк, где есть непустые значения
                    # df_filtered[col].dropna() возвращает Series только с непустыми значениями,
                    # .index.tolist() берет их исходные индексы.
                    indices_with_data = df_filtered.index[~is_empty_or_null_like].tolist()
                    sparsely_filled_columns_info[col] = indices_with_data
                    self.logger.warning(
                        f"Колонка '{col}' (тип '{product_type}') заполнена менее чем на {limit_percentage:.1f}%"
                        f"({fill_percentage:.2f}%). Непустые значения находятся в строках: {indices_with_data}"
                    )
                # --- КОНЕЦ НОВОГО КОДА ---
        
        # Выводим сводную информацию о редко заполненных колонках, если таковые есть
        if sparsely_filled_columns_info:
            self.logger.info(f"Сводка по редко заполненным колонкам для типа '{product_type}': {sparsely_filled_columns_info}")
        else:
            self.logger.info(f"Для типа '{product_type}' не найдено колонок, заполненных менее чем на {limit_percentage:.1f}%.")
        ##############################################################

        # Форматируем список характеристик для более читаемого лога ## ДОБАВЛЕНА
        formatted_features_for_log = [ ## ДОБАВЛЕНА
            f"'{f['name']}' ({f['filled_rows']}, {f['fill_percentage']:.1f}%)" ## ДОБАВЛЕНА
            for f in full_list_of_features ## ДОБАВЛЕНА
        ] ## ДОБАВЛЕНА
        self.logger.info(f"Найденные характеристики для типа '{product_type}': {formatted_features_for_log}") ## ИЗМЕНЕНА
        ### self.logger.info(f"Найденные характеристики для типа '{product_type}': {list_of_features}") ## УДАЛЕНА

        return list_of_features