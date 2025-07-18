# orchestrator.py - ГЛАВНЫЙ СКРИПТ-ОРКЕСТРАТОР

import asyncio
import os
import json
import sys
import pandas as pd

# Импорт необходимых классов
from config import AppConfig
from app_logger import AppLogger

# Импортируем обновленные классы как модули
from extract_product_type import ProductTypeExtractor
from process_features_output import DataProcessor
from extract_features_from_item import ItemFeatureExtractor
from final_model import FinalModel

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
        self.final_output_json_filepath = 'final_output.json'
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


    async def _save_final_output(self, data: dict):
        """Сохраняет финальный вывод в final_output.json."""
        try:
            with open(self.final_output_json_filepath, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=4)
            self.logger.info(f"Финальный вывод успешно сохранен в '{self.final_output_json_filepath}'.")
        except Exception as e:
            self.logger.error(f"Ошибка при сохранении финального вывода в '{self.final_output_json_filepath}': {e}")

    async def _process_and_save_final_output(self):
        """
        Читает final_output.json, извлекает 'артикул товара' и 'наименование товара'
        или сообщение об отсутствии совпадений, и сохраняет их в result.txt.
        """
        self.logger.info(f"Начинаем постобработку final_output.json и сохранение в {self.result_output_filepath}.")
        try:
            if not os.path.exists(self.final_output_json_filepath):
                self.logger.warning(f"Файл '{self.final_output_json_filepath}' не найден для постобработки.")
                return

            with open(self.final_output_json_filepath, 'r', encoding='utf-8') as f:
                final_data = json.load(f)

            output_line = ""

            # Проверяем, является ли это объект с сообщением "Извините, но совпадений..."
            if isinstance(final_data, dict) and "message" in final_data:
                if final_data["message"] == "Извините, но совпадений с Вашим запросом не найдено.":
                    output_line = final_data["message"] + "\n"
                    self.logger.info(f"Обнаружено сообщение об отсутствии совпадений: '{output_line.strip()}'")
                else:
                    self.logger.warning(f"Неожиданное сообщение в final_output.json: '{final_data['message']}'.")
                    output_line = "Ошибка: Неизвестное сообщение в файле final_output.json\n"
            # Если это список с одним JSON-объектом
            elif isinstance(final_data, list) and len(final_data) > 0 and isinstance(final_data[0], dict):
                item = final_data[0]
                article = item.get("артикул товара", "N/A")
                product_name = item.get("наименование товара", "N/A")
                output_line = f"{article} {product_name}\n"
            else:
                self.logger.warning(f"Неожиданный формат данных в '{self.final_output_json_filepath}'.")
                output_line = "Ошибка: Неизвестный формат данных в файле final_output.json\n"

            with open(self.result_output_filepath, 'w', encoding='utf-8') as f_out:
                f_out.write(output_line)
            self.logger.info(f"Успешно сохранено '{output_line.strip()}' в '{self.result_output_filepath}'.")

        except json.JSONDecodeError as e:
            self.logger.error(f"Ошибка декодирования JSON при постобработке '{self.final_output_json_filepath}': {e}")
            with open(self.result_output_filepath, 'w', encoding='utf-8') as f_out:
                f_out.write("Ошибка: Неверный формат JSON в final_output.json\n")
        except Exception as e:
            self.logger.error(f"Ошибка при постобработке и сохранении в '{self.result_output_filepath}': {e}")
            with open(self.result_output_filepath, 'w', encoding='utf-8') as f_out:
                f_out.write(f"Ошибка: Непредвиденная ошибка при постобработке: {e}\n")


    async def run_pipeline(self):
        """Запускает полный конвейер обработки."""
        self.logger.info("--- Начинаем выполнение конвейера оркестратора ---")
        try:
            # Шаг 1: Чтение входного текста
            input_text = await self._read_input_text()
            if not input_text:
                self.logger.critical("Входной текст пуст. Прерывание конвейера.")
                # Сохраняем пустой выход или сообщение об ошибке, если вход пуст
                await self._save_final_output({"error": "Input text is empty."})
                await self._process_and_save_final_output() # Добавляем вызов для обработки и сохранения
                return

            # Шаг 2: Извлечение типа товара
            product_type = await self.product_type_extractor.extract_type(input_text)
            self.logger.info(f"Определен тип товара: '{product_type}'.")

            # Шаг 3: Получение списка характеристик на основе типа товара
            list_of_features = self.data_processor.get_features_list(
                self.full_dataset_json_filepath,
                product_type
            )
            if not list_of_features:
                self.logger.warning(f"Не удалось получить список характеристик для типа '{product_type}'. Продолжаем с пустым списком.")

            self.logger.info(f"Сформирован список характеристик для извлечения: {list_of_features}")

            # Шаг 4: Извлечение конкретных характеристик товара
            self.logger.info("Начинаем извлечение конкретных характеристик товара.")
            final_extracted_features = await self.item_feature_extractor.extract_features(
                input_text,
                list_of_features
            )

            if "error" in final_extracted_features:
                self.logger.error(f"Произошла ошибка на этапе извлечения характеристик: {final_extracted_features.get('error', 'Неизвестная ошибка')}")
                await self._save_extracted_features(final_extracted_features)
            elif not final_extracted_features:
                self.logger.warning("Извлеченные характеристики пусты. Возможно, модель не нашла данных или произошла внутренняя ошибка.")
                await self._save_extracted_features({"status": "No features extracted", "details": "Model returned empty data or encountered an issue."})
            else:
                self.logger.info("Все характеристики успешно извлечены.")
                await self._save_extracted_features(final_extracted_features)

            # Шаг 5: Загрузка filtered_DF
            filtered_df = await self._load_filtered_df()
            if filtered_df.empty:
                self.logger.warning("Отфильтрованный DataFrame пуст. Это может повлиять на финальный вывод.")

            # Шаг 6: Формирование финального вывода с помощью FinalModel
            self.logger.info("Начинаем формирование финального вывода с помощью FinalModel.")
            final_output = await self.final_model.generate_final_output(
                extracted_features=final_extracted_features,
                filtered_DF=filtered_df
            )
            await self._save_final_output(final_output)

            # Шаг 7: Постобработка и сохранение в result.txt
            await self._process_and_save_final_output()

        except FileNotFoundError as e:
            self.logger.critical(f"Критическая ошибка: Необходимый файл не найден: {e}")
            await self._save_final_output({"error": f"Critical file not found: {e}"})
            await self._process_and_save_final_output() # Добавляем вызов для обработки и сохранения
        except Exception as e:
            self.logger.critical(f"Критическая непредвиденная ошибка в конвейере: {e}")
            await self._save_final_output({"error": f"Unexpected critical error in pipeline: {e}"})
            await self._process_and_save_final_output() # Добавляем вызов для обработки и сохранения
        finally:
            self.logger.info("--- Завершено выполнение конвейера оркестратора ---")


if __name__ == "__main__":
    orchestrator = Orchestrator()
    asyncio.run(orchestrator.run_pipeline())