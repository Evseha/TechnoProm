# orchestrator.py - ГЛАВНЫЙ СКРИПТ-ОРКЕСТРАТОР

import asyncio
import os
import json
import sys
import pandas as pd
from typing import Union # Добавлено для типизации

# Импорт необходимых классов
from config import AppConfig
from app_logger import AppLogger

# Импортируем обновленные классы как модули
from extract_product_type import ProductTypeExtractor
from process_features_output import DataProcessor
from extract_features_from_item import ItemFeatureExtractor
from final_model import FinalModel
from df_filtering import DataFrameFiltering

class Orchestrator:
    """
    Класс-оркестратор, объединяющий работу трех (теперь четырех) основных скриптов
    для комплексного извлечения характеристик товара и формирования финального вывода.
    """
    def __init__(self):
        self.config = AppConfig()
        self.logger = AppLogger("orchestrator_log.log", is_resume=False)

        self.input_text_filepath = 'input.txt'
        self.full_dataset_json_filepath = 'output.json'
        self.filtered_df_filepath = 'filtered_DF.json'
        self.extracted_features_filepath = 'extracted_features.json'
        self.result_output_filepath = 'result.txt'


        self.product_type_extractor = ProductTypeExtractor(logger=self.logger)
        self.data_processor = DataProcessor(logger=self.logger)
        self.item_feature_extractor = ItemFeatureExtractor(logger=self.logger)
        self.final_model = FinalModel(logger=self.logger)

    async def _read_input_text(self) -> str:
        """Читает входной текст из файла input.txt."""
        try:
            with open(self.input_text_filepath, 'r', encoding='utf-8') as f:
                text = f.read()
                self.logger.info(f"Входной текст успешно прочитан из '{self.input_text_filepath}'. Длина: {len(text)} символов.")
                return text
        except FileNotFoundError:
            self.logger.error(f"Файл '{self.input_text_filepath}' не найден.")
            raise
        except Exception as e:
            self.logger.error(f"Ошибка при чтении файла '{self.input_text_filepath}': {e}")
            raise

    async def _load_filtered_df(self) -> pd.DataFrame:
        """Загружает filtered_DF из файла filtered_DF.json."""
        if not os.path.exists(self.filtered_df_filepath):
            self.logger.warning(f"Файл '{self.filtered_df_filepath}' не найден. Возвращаем пустой DataFrame.")
            return pd.DataFrame()
        try:
            with open(self.filtered_df_filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            df = pd.DataFrame(data)
            self.logger.info(f"Отфильтрованный DataFrame успешно загружен из '{self.filtered_df_filepath}'. Строк: {len(df)}.")
            return df
        except json.JSONDecodeError as e:
            self.logger.error(f"Ошибка декодирования JSON из '{self.filtered_df_filepath}': {e}. Возвращаем пустой DataFrame.")
            return pd.DataFrame()
        except Exception as e:
            self.logger.error(f"Ошибка при загрузке filtered_DF из '{self.filtered_df_filepath}': {e}. Возвращаем пустой DataFrame.")
            return pd.DataFrame()


    async def _save_extracted_features(self, data: dict):
        """Сохраняет промежуточные извлеченные характеристики в extracted_features.json."""
        try:
            with open(self.extracted_features_filepath, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=4)
            self.logger.info(f"Промежуточные извлеченные характеристики сохранены в '{self.extracted_features_filepath}'.")
        except Exception as e:
            self.logger.error(f"Ошибка при сохранении промежуточных характеристик в '{self.extracted_features_filepath}': {e}")


    async def _get_final_output_data(self, data: Union[dict, list]) -> Union[dict, list]:
        """
        Метод _save_final_output переименован в _get_final_output_data
        и теперь просто возвращает данные, не сохраняя их на диск.
        """
        
        return data

    async def _process_and_save_final_output(self, final_data: Union[dict, list]):
        """
        Принимает финальный JSON-ответ от модели (в памяти),
        извлекает 'артикул товара' и 'наименование товара'
        или сообщение об отсутствии совпадений, и сохраняет их в result.txt.
        """
        self.logger.info(f"Начинаем постобработку финальных данных и сохранение в {self.result_output_filepath}.")
        try:
            output_line = ""

            # Проверяем, является ли это объект с сообщением "Извините, но совпадений..."
            if isinstance(final_data, dict) and "message" in final_data:
                if final_data["message"] == "Извините, но совпадений с Вашим запросом не найдено.":
                    output_line = final_data["message"] + "\n"
                    self.logger.info(f"Обнаружено сообщение об отсутствии совпадений: '{output_line.strip()}'")
                else:
                    self.logger.warning(f"Неожиданное сообщение в финальных данных: '{final_data['message']}'.")
                    output_line = "Ошибка: Неизвестное сообщение в финальных данных\n"
            # Если это список с одним JSON-объектом
            elif isinstance(final_data, list) and len(final_data) > 0 and isinstance(final_data[0], dict):
                item = final_data[0]
                article = item.get("артикул товара", "N/A")
                product_name = item.get("наименование товара", "N/A")
                output_line = f"{article} {product_name}\n"
            else:
                self.logger.warning(f"Неожиданный формат финальных данных: {final_data}.")
                output_line = "Ошибка: Неизвестный формат финальных данных\n"

            with open(self.result_output_filepath, 'w', encoding='utf-8') as f_out:
                f_out.write(output_line)
            self.logger.info(f"Успешно сохранено '{output_line.strip()}' в '{self.result_output_filepath}'.")

        except Exception as e:
            self.logger.error(f"Ошибка при постобработке и сохранении в '{self.result_output_filepath}': {e}")
            with open(self.result_output_filepath, 'w', encoding='utf-8') as f_out:
                f_out.write(f"Ошибка: Непредвиденная ошибка при постобработке: {e}\n")


    async def run_pipeline(self):
        """Запускает полный конвейер обработки."""
        
        final_output_data_for_postprocessing = None # Добавлена переменная для хранения финальных данных

        try:
            # Шаг 1: Чтение входного текста
            input_text = await self._read_input_text()
            if not input_text:
                self.logger.critical("Входной текст пуст. Прерывание конвейера.")
                # Если вход пуст, формируем сообщение об ошибке, которое будет передано для постобработки
                final_output_data_for_postprocessing = {"error": "Input text is empty.", "message": "Ошибка: Входной текст пуст."}
                return # Возвращаемся, чтобы не продолжать пайплайн

            # Шаг 2: Извлечение типа товара
            product_type = await self.product_type_extractor.extract_type(input_text)

            # Шаг 3: Получение списка характеристик на основе типа товара
            list_of_features = self.data_processor.get_features_list(
                self.full_dataset_json_filepath,
                product_type
            )
            if not list_of_features:
                self.logger.warning(f"Не удалось получить список характеристик для типа '{product_type}'. Продолжаем с пустым списком.")

            # Шаг 4: Извлечение конкретных характеристик товара
            self.logger.info("Начинаем извлечение конкретных характеристик товара.")
            final_extracted_features = await self.item_feature_extractor.extract_features(
                input_text,
                list_of_features
            )

            if "error" in final_extracted_features:
                self.logger.error(f"Произошла ошибка на этапе извлечения характеристик: {final_extracted_features.get('error', 'Неизвестная ошибка')}")
                await self._save_extracted_features(final_extracted_features) # Пока сохраняем извлеченные характеристики
                # Если ошибка на этом этапе, формируем данные для постобработки
                final_output_data_for_postprocessing = {"error": "Feature extraction failed", "message": final_extracted_features.get('error', 'Ошибка при извлечении характеристик.')}
                return # Возвращаемся

            elif not final_extracted_features:
                self.logger.warning("Извлеченные характеристики пусты. Возможно, модель не нашла данных или произошла внутренняя ошибка.")
                await self._save_extracted_features({"status": "No features extracted", "details": "Model returned empty data or encountered an issue."}) # Пока сохраняем извлеченные характеристики
                final_output_data_for_postprocessing = {"status": "No features extracted", "message": "Извлеченные характеристики пусты."}
                return # Возвращаемся

            else:
                await self._save_extracted_features(final_extracted_features)

            # Шаг 4.5 Получение DF_type

            # Читаем главную БД в Датафрейм
            df_full = pd.read_json('output.json')

            # ДФ изделий выбранного типа
            df_type = df_full[df_full['тип изделия'] == product_type].copy().dropna(axis='columns', how='all')

            ### ##########
            ### s_lower_stripped = df_full[df_full['тип изделия'] == product_type].astype(str).str.strip().str.lower() ## ДОБАВЛЕНА
            ### 
            ### # Определяем маску для значений, которые считаются "пустыми" или "null-подобными" ## ДОБАВЛЕНА
            ### is_empty_or_null_like = (s_lower_stripped == '') | \
            ###                     (s_lower_stripped == 'null') | \
            ###                     (s_lower_stripped == 'nan') | \
            ###                     (s_lower_stripped == 'none') ## ДОБАВЛЕНА
            ### 
            ### # Если есть хотя бы одно значение, которое НЕ является пустым/null-подобным
            ### if (~is_empty_or_null_like).any(): ## ИЗМЕНЕНА
            ### ### if df_filtered[col].notna().any():  ## УДАЛЕНА
            ### ##########

            # Шаг 5: Загрузка filtered_DF
            print('=================================')
            print(df_type.head()    )
            print(final_extracted_features)
            print('=================================')
            filterer = DataFrameFiltering()
            filtered_json, filtered_df = filterer.extract(df_type, final_extracted_features)
            #filtered_df = await self._load_filtered_df()
            if filtered_df.empty:
                self.logger.warning("Отфильтрованный DataFrame пуст. Это может повлиять на финальный вывод.")
                # Если filtered_df пуст, это может привести к тому, что final_model вернет "нет совпадений"
                # Мы не прерываемся здесь, а передаем пустой DF дальше, final_model сама решит.

            # Шаг 6: Формирование финального вывода с помощью FinalModel
            
            final_output = await self.final_model.generate_final_output(
                extracted_features=final_extracted_features,
                filtered_DF=filtered_df
            )
            # Вместо сохранения на диск, получаем данные для постобработки
            final_output_data_for_postprocessing = await self._get_final_output_data(final_output)

        except FileNotFoundError as e:
            self.logger.critical(f"Критическая ошибка: Необходимый файл не найден: {e}")
            final_output_data_for_postprocessing = {"error": f"Critical file not found: {e}", "message": f"Ошибка: Отсутствует критический файл: {e}"}
        except Exception as e:
            self.logger.critical(f"Критическая непредвиденная ошибка в конвейере: {e}")
            final_output_data_for_postprocessing = {"error": f"Unexpected critical error in pipeline: {e}", "message": f"Ошибка: Непредвиденная критическая ошибка: {e}"}
        finally:
            # Шаг 7: Постобработка и сохранение в result.txt
            # Этот шаг должен быть выполнен в любом случае, если final_output_data_for_postprocessing установлен
            if final_output_data_for_postprocessing is not None:
                await self._process_and_save_final_output(final_output_data_for_postprocessing)
            else:
                self.logger.warning("Не удалось получить данные для постобработки финального вывода.")

            self.logger.info("--- Завершено выполнение конвейера оркестратора ---")


if __name__ == "__main__":
    orchestrator = Orchestrator()
    asyncio.run(orchestrator.run_pipeline())