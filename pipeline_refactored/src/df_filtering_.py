# df_filtering

import re
import ast
import math
import json
import pandas as pd
from typing import Dict, List, Tuple, Any, Optional

from .config_ import AppConfig
from .app_logger_ import AppLogger
from .utils import Utils

class DataFrameFiltering ():    
    def __init__(self, config: AppConfig, logger: AppLogger, db: dict):
        self.config = config
        self.logger = logger
        
        self.tolerance_data = self.config.measurement_tolerance
        self.ignore_list = self.config.ignore_list_FILTERED_BD_BY_JSON
        self.not_ignore_range_tolerance = self.config.not_ignore_range_tolerance

    def extract(self, df_filtered:pd.DataFrame, features_data:Dict) -> Tuple[Dict, pd.DataFrame]:
        """
        Главный метод фильтрации списка изделий по характеристикам.
        
        :param df_filtered:     ДФ для группы строк по типу изделия.
        :param features_data:   словарь характеристик для фильтрации.

        :returns Dict:    словарь характеристик с отсортированными В*Ш*Д.
        :returns Dict:    отфильтрованный ДФ в формате .json.
        """
        # Создаем новый датафрейм для фильтрации списка
        filtered_df = df_filtered.copy()
        sorted_features_data = {}
	
        # Проходимся по каждой характеристике и извлекаем значения из .json
        if features_data: # Проверяем, что данные были успешно загружены

            # Сортируем в характеристиках линейные размеры: Д*Ш*В по убыванию.
            sorted_features_data = self._check_gabarites_in_json(features_data)

            print("\nИзвлеченные характеристики и их значения:")
            for characteristic, value in sorted_features_data.items():
                # Если характеристика в игнорируемых в config.yaml, пропускаем
                if characteristic in self.ignore_list:
                    continue
                # Если значение характеристики == null / None, пропускаем
                if value in [None, 'null']:
                    continue

                print(f"- {characteristic}: {value}")
                display_columns = ['артикул товара', characteristic]


                # Допуск от заказчика по выбранной характеристике
                # берется из config.yaml если есть, иначе = 0
                tolerance = 0
                if self.not_ignore_range_tolerance:                     
                    tolerance = self.tolerance_data.get(characteristic, 0)

                # Фильтруем ДФ по характеристике и ее значению с учетом допуска
                new_df = self._filter_by_range(filtered_df, characteristic, value, tolerance)

                if len(new_df) == 0:
                    print(f"По [{characteristic}] пусто. Игнорируем фильтрацию.")
                    ###############################################################
                    # Блок для теста пропуска значений.
                    ###############################################################
                    print(f"{'-' * 40}")
                    existing_columns_before = [col for col in display_columns if col in filtered_df.columns]
                    print(f"До фильтрации по [{characteristic}] == [{value}] было {len(filtered_df)} строк.")
                    print(filtered_df[existing_columns_before])

                    existing_columns_after = [col for col in display_columns if col in new_df.columns]
                    print(f"По [{characteristic}] == [{value}] отфильтровалось до {len(new_df)} строк.")
                    print(new_df[existing_columns_after])
                    ###############################################################

                else:
                    print(f"{'-' * 40}")
                    existing_columns_before = [col for col in display_columns if col in filtered_df.columns]
                    print(f"До фильтрации по [{characteristic}] == [{value}] было {len(filtered_df)} строк.")
                    print(filtered_df[existing_columns_before])

                    filtered_df = new_df.copy()
                    existing_columns_after = [col for col in display_columns if col in filtered_df.columns]
                    print(f"По [{characteristic}] == [{value}] отфильтровалось до {len(filtered_df)} строк.")
                    print(filtered_df[existing_columns_after])

        print(f"{'-' * 40}")
        print(filtered_df)
        print(f"{'-' * 40}")

#        # Перевод в .json
#        output_filepath = 'filtered_DF.json'            ## Имя временного выходного файла
#        df_json = self._to_json(filtered_df, output_filepath)

        return sorted_features_data, filtered_df

    def _filter_by_range(self, df: pd.DataFrame, column_name: str, value: str|int|float, tolerance:int = 0) -> pd.DataFrame:
        """
        Фильтрует df по колонке column_name на основе значения value.
        - Если value число: фильтрует на точное совпадение.
        - Если value строка вида "x > N", "A < x <= B": фильтрует по условию.
        - Если ошибка: возвращает оригинальный df.
        - Если пустой результат: возвращает пустой df.

        :params df (pd.DataFrame): df для фильтрации.
        :params column_name (str): имя колонки, по которой происходит фильтрация.
        :params value (str|int|float): значение фильтрации.
        :params tolerance (int): допуск на значение.

        :returns result_df: отфильтрованный df.
        """

        FLOAT_DIGIT = r'\d+(?:\.\d+)?'          # описание float-числа для регэкспа
        OPER = r'[<>]=?'                        # описание опеации сравнения для регэкспа

        if column_name not in df.columns:
            return df  # Колонка не существует — ничего не меняем

        df = self._prepare_df_for_filtering(df, column_name, value)

        # Если после подготовки df стал пустым, нет смысла продолжать
        if df.empty:
            return df

        ## ИЗМЕНЕНО
        # Если колонка заполнена только "пустыми" или "null-подобными" значениями, то игнорировать ее
        if Utils.is_column_empty_like(df, column_name):
            return df # Колонка пуста — ничего не меняем

        # Целевая колонка для фильтрации
        col = df[column_name]
        # Тип данных колонки из датафрейма
        col_type = col.dtype.type  # например numpy.int64, numpy.float64

        try:
            #result_df = df.copy()
            ############################################################
            # СИТУАЦИЯ 1. value = число
            ############################################################
            if isinstance(value, (int, float)):
                print(f"СИТУАЦИЯ 1. {value} = число")
                # Обнуляем допуск, если длина короче 1000 (не длинномер)
                if column_name.lower() == 'длина' and value < 1000:
                   tolerance = 0 
                # Допуск не превращает value в диапазон
                if tolerance == 0:
                    # Пробуем привести значение к типу колонки
                    cast_value = col_type(value)
                    result_df = df[col == cast_value]
                    return result_df
                # Допуск превращает value в диапазон
                else:
                    value = f'{value} <= x <= {value}'

            ############################################################
            # СИТУАЦИЯ 2. value = строка-диапазон (присутствует один из символов '<', '>')
            ############################################################
            if isinstance(value, str) and any(symb in value for symb in ['<', '>']):              ## 'какой-то' из символов 'являются < или >' в строке value
                print(f"СИТУАЦИЯ 2. {value} = строка-диапазон (присутствует один из символов '<', '>')")
                # Очищаем значение от пробелов                
                cleaned_value = re.sub(r'\s*', '', value)
                # Разбираем регуляркой 2ное условие типа A [<=>] x [<=>] B:
                two_side = re.match(fr'^({FLOAT_DIGIT})({OPER})x({OPER})({FLOAT_DIGIT})$', cleaned_value)
                # Разбираем регуляркой 1ное условие типа A [<=>] x или x [<=>] B:
                one_side = re.match(fr'^({FLOAT_DIGIT})({OPER})x$|^x({OPER})({FLOAT_DIGIT})$', cleaned_value)

                #print(f">>> value: [{value}]")
                if two_side:
                    print(f">>> 2ное условие")
                    # работает как для условий типа A < x < B, так и для условий типа A > x > B.
                    num_left, op_left, op_right, num_right = two_side.groups()
                    #print(f">>> {num_left=}, {op_left=}, {op_right=}, {num_right=}")

                    # Блок учета tolerance в условии
                    if '<' in op_left:
                        num_left = float(num_left) - tolerance
                    elif '>' in op_left:
                        num_left = float(num_left) + tolerance
                    if '<' in op_right:
                        num_right = float(num_right) + tolerance
                    elif '>' in op_right:
                        num_right = float(num_right) - tolerance
                    
                    # Меняем x на выражение с колонкой и выполняем
                    expr = f'({num_left} {op_left} df["{column_name}"]) & (df["{column_name}"] {op_right} {num_right})'
                    #print(f">>> ФИЛЬТР: {expr=}")
                    # Создаем маску для фильтрации датафрейма
                    mask = eval(expr)
                    #print(f">>> {mask=}")
                    # Фильтруем датафрейм
                    result_df = df[mask]
                    return result_df

                # Разбираем регуляркой 1ное условие типа A [<=>] x или B [<=>] x:
                elif one_side:
                    num_left, op_left, op_right, num_right = one_side.groups()
                    # Меняем x на выражение с колонкой и выполняем с учетом tolerance
                    # Число в выражении слева: A [<>]=? x
                    if op_left:
                        if '<' in op_left:          ## A <=? x
                            expr = f'({float(num_left) - tolerance} {op_left} df["{column_name}"])'
                        else:                       ## A >=? x
                            expr = f'({float(num_left) + tolerance} {op_left} df["{column_name}"])'
                    # Число в выражении справа: x [<>]=? B
                    else:
                        if '<' in op_right:          ## x <=? B
                            expr = f'(df["{column_name}"] {op_right} {float(num_right) + tolerance})'
                        else:                       ## x >=? B
                            expr = f'(df["{column_name}"] {op_right} {float(num_right) - tolerance})'
                    #############################################################

                    # Создаем маску для фильтрации датафрейма
                    mask = eval(expr)
                    # Фильтруем датафрейм
                    result_df = df[mask]
                    return result_df

                else:
                    # Строка, но не условие — возможно, опечатка
                    return df
            ############################################################
            # СИТУАЦИЯ 3. value = строка-список (присутствует в начале '[' и в конце ']')
            ############################################################
            is_list_like = isinstance(value, list) or \
                           (isinstance(value, str) and value.strip().startswith('[')) or \
                            self._is_string_a_number_list(value)

            if is_list_like:
                print(f"СИТУАЦИЯ 3. {value} = строка-список. Тип: {type(value)}")

                # Шаг 3.1: Получаем эталонный отсортированный список
                target_sorted_list = self._sort_list_from_value(value)  
                print(f">>> 3. {target_sorted_list} = эталонный отсортированный список. Тип: {type(target_sorted_list)}")

                # Если не удалось создать эталон (например, value="[1, 'текст']"),
                # то и сравнивать не с чем. Игнорируем это поле.    
                if target_sorted_list is None:    
                    print(f"ОШИБКА: Не удалось разобрать искомое значение-список: {value}. Фильтрация по этому полю пропускается.") ## ДОБАВЛЕНА
                    return df

                # Шаг 3.2: Фильтруем DataFrame, применяя тот же метод
                # astype(object) помогает pandas правильно обработать сравнение списков
                #mask = col.astype(object).apply(self._sort_list_from_value) == target_sorted_list
                mask = col.astype(object).apply(lambda cell: self._sort_list_from_value(cell) == target_sorted_list)

                print(f">>> 3. {mask} = Фильтруем DataFrame, применяя тот же метод")


                result_df = df[mask]
                return result_df
            
            ############################################################
            # СИТУАЦИЯ 4. value = остальные ситуации
            ############################################################
            print(f"СИТУАЦИЯ 4. {value} = остальные ситуации. Тип: {type(value)}")
            # Пробуем привести значение к типу колонки
            cast_value = col_type(value)
            result_df = df[col == cast_value]
            return result_df

        except Exception as e:
            # Любая ошибка — возвращаем оригинал
            print(f"ОШИБКА в _filter_by_range: {e}") ## ДОБАВЛЕНА (для отладки)
            return df
    
    def _check_gabarites_in_json(self, features_data:Dict) -> Dict:
        """
        Проверяет входящий .json на наличие характеристик высота/ширина/длина
        и соответствие их значений правилу:
        высота <= ширина <= длина
        Меняет указанные значения местами, чтобы привести к правильному порядку.

        :param features_data (Dict): словарь характеристик исследуемого товара в формате .json

        :return modified_features_data (Dict): обновленный словарь характеристик исследуемого товара в формате .json
        """

        modified_features_data = features_data.copy()
        print("\nПроверяем характеристики и их значения:")
        length = 0
        width = 0
        heigth = 0

        length_present = False
        width_present = False
        heigth_present = False

        length_changed = False
        heigth_changed = False
        width_changed = False

        for characteristic, value in features_data.items():
            # None-значения игнорируем
            if value is None:
                continue

            # Иные "пустые" значения игнорируем
            if isinstance(value, str):
                clean_value = value.strip().lower()
                if clean_value in ['', 'null', 'nan', 'n/a', '-']:
                    continue

            # NaN-значения игнорируем
            if isinstance(value, float) and math.isnan(value):
                continue

            try:
                converted_value = float(value)

                # Длина должна быть числом
                if characteristic.lower().strip() == 'длина':
                    length_present = True
                    length = converted_value

                # Ширина должна быть числом
                elif characteristic.lower().strip() == 'ширина':
                    width_present = True
                    width = converted_value

                # Высота должна быть числом
                elif characteristic.lower().strip() == 'высота':
                    heigth_present = True
                    heigth = converted_value

                else:
                    continue
            except (ValueError, TypeError):
                continue

        print(f"ПРОВЕРКА: Длина: {length}, ширина: {width}, высота: {heigth}")

        # Если параметр есть и в него вносились изменения
        if length_present and width_present and length < width:
            length, width = width, length
            length_changed = True
            width_changed = True
        if length_present and heigth_present and length < heigth:
            length, heigth = heigth, length
            length_changed = True
            heigth_changed = True
        if width_present and heigth_present and width < heigth:
            heigth, width = width, heigth
            heigth_changed = True
            width_changed = True

        if length_present and length_changed:
            modified_features_data['длина'] = length
            print(f"Новое значение длины = {length}")
        if width_present and width_changed:
            modified_features_data['ширина'] = width
            print(f"Новое значение ширины = {width}")
        if heigth_present and heigth_changed:
            modified_features_data['высота'] = heigth
            print(f"Новое значение высоты = {heigth}")

        return modified_features_data

    def _prepare_df_for_filtering(self, df:pd.DataFrame, column_name:str, value:Any) -> pd.DataFrame:
        """
        Подготавливает DataFrame для фильтрации, оставляя в целевой колонке
        только данные, совместимые с типом искомого значения.
        - Если value - число или диапазон, оставляет в колонке только числа.
        - Если value - список или строка-список, оставляет в колонке только строки-списки.
        - В остальных случаях возвращает df без изменений.

        :param df: Исходный DataFrame для подготовки.
        :param column_name: Имя колонки, которую нужно очистить.
        :param value: Искомое значение, по типу которого определяется фильтрация.
        :return: DataFrame с "очищенной" колонкой или исходный DataFrame.
        """

        # Если колонка не существует, ничего не делаем
        if column_name not in df.columns:
            return df
        
        # СИТУАЦИЯ 1: Требуются числовые данные
        is_numeric_search = self._is_convertible_to_float(value) or \
                            (isinstance(value, str) and any(c in value for c in ['<', '>']))
        
        if is_numeric_search:
            # Преобразуем колонку в числа, заменяя ошибки на NaN
            s_num = pd.to_numeric(df[column_name], errors='coerce')
            # Создаем маску, чтобы оставить только строки, где было успешное преобразование
            mask = s_num.notna()
            return df[mask]
        

        # СИТУАЦИЯ 2: Требуются данные в виде списков
        is_list_search = isinstance(value, list) or \
                         (isinstance(value, str) and value.strip().startswith('[')) or \
                         self._is_string_a_number_list(value)

        if is_list_search:
            # Создаем маску, чтобы оставить только строки, которые выглядят как списки
            # astype(str) делает проверку безопасной, даже если в колонке есть числа
            mask = df[column_name].astype(str).str.strip().str.startswith('[')
            return df[mask]

        # Если ни один критерий не подошел (например, value - это обычная строка),
        # то возвращаем DataFrame без изменений.
        return df

    def _is_string_a_number_list(self, item: Any) -> bool:
            """
            Проверяет, является ли переданный объект строкой,
            состоящей из одного или нескольких чисел, разделенных запятыми.

            :param item: Объект для проверки.
            :return: True, если это строка-список чисел, иначе False.
            """
            if not isinstance(item, str) or ',' not in item:
                return False
            
            # Разделяем строку по запятой
            parts = item.split(',')
            
            # Если после разделения пусто или есть пустые части (как в "1,,2") - это невалидно
            if not parts or any(p.strip() == '' for p in parts):
                return False
                
            try:
                # Пытаемся преобразовать каждую часть в float.
                # Если хотя бы одна не преобразуется, except поймает ошибку.
                for part in parts:
                    float(part.strip())
                return True  # Все части успешно преобразованы
            except ValueError:
                return False # Нашлась часть, которая не является числом
    
    def _is_convertible_to_float(self, item: Any) -> bool:
            """Проверяет, можно ли объект безопасно преобразовать во float."""
            if isinstance(item, (int, float)):
                return True
            if isinstance(item, str):
                try:
                    float(item)
                    return True # Строка успешно преобразована в число
                except (ValueError, TypeError):
                    return False
            return False
        
    def _sort_list_from_value(self, value: Any) -> Optional[List[float]]:
        """
        Принимает значение (которое УЖЕ ПРОВЕРЕНО на то, что это list 
        или list-like-string) и пытается превратить его в отсортированный 
        список чисел (float). Возвращает None в случае ошибки парсинга.
        """
        try:
            # Шаг 1: Превращаем значение в объект списка Python.
            if isinstance(value, str):
                clean_str = value.strip()
                if not clean_str.startswith('['):
                    clean_str = f"[{clean_str}]"
                parsed_list = ast.literal_eval(clean_str)
            else: # Сюда попадаем, если value - это уже list
                parsed_list = value

            # Шаг 2: Превращаем все элементы в float и сортируем.
            return sorted([float(x) for x in parsed_list])

        except (ValueError, SyntaxError, TypeError):
            # Эта ошибка случится, если список содержит нечисловые значения.
            return None
        
    def prepare_typed_dataframe(self, full_df: pd.DataFrame, product_type: str) -> pd.DataFrame:
        """
        Фильтрует основной DataFrame по типу продукта и очищает его от
        полностью пустых или "null-подобных" столбцов.
        """        
        df_type = full_df[full_df['тип изделия'] == product_type].copy()
        
        if df_type.empty:
            self.logger.warning("Отфильтрованный DataFrame пуст. Это может повлиять на финальный вывод.")
            return df_type # Возвращаем пустой DF, если для типа нет данных

        cols_to_drop = []
        for col in df_type.columns:
            if Utils.is_column_empty_like(df_type, col):
                cols_to_drop.append(col)

        return df_type.drop(columns=cols_to_drop)
    
###    def _is_column_empty_like(self, df: pd.DataFrame, column_name: str) -> bool:
###        """
###        Проверяет, является ли столбец "псевдопустым", т.е. содержит
###        только NaN, None, пустые строки или строки 'null'/'nan'/'none'.
###        """
###        if column_name not in df.columns:
###            return True # Если столбца нет, считаем его пустым
###
###        series = df[column_name]
###        series_str = series.astype(str).str.strip().str.lower()
###        
###        is_empty_like = (
###            series_str.isin(['', 'null', 'nan', 'none']) | 
###            series.isna()
###        )
###        
###        return is_empty_like.all()