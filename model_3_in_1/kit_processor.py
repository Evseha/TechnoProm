# kit_processor.py
import json
import os
from typing import Dict, Any

class KitProcessor:
    """
    Класс для обработки информации о комплектации товара по артикулу.
    Получает артикул от оркестратора и использует данные из kits.json и output.json.
    """
    def __init__(self, logger, kits_json_filepath: str = 'kits.json', output_json_filepath: str = 'output.json'):
        self.logger = logger
        self.kits_json_filepath = kits_json_filepath
        self.output_json_filepath = output_json_filepath
        self.article_to_name_map = self._load_output_data()

    def _load_output_data(self) -> Dict[str, str]:
        """
        Загружает данные из output.json и создает словарь для быстрого поиска наименований по артикулу.
        """
        article_to_name_map = {}
        try:
            with open(self.output_json_filepath, 'r', encoding='utf-8') as f:
                output_data = json.load(f)
            for item in output_data:
                if "артикул товара" in item and "наименование товара" in item:
                    article_to_name_map[item["артикул товара"]] = item["наименование товара"]
            self.logger.info(f"Данные из '{self.output_json_filepath}' успешно загружены для сопоставления наименований.")
        except FileNotFoundError:
            self.logger.error(f"Ошибка: Файл '{self.output_json_filepath}' не найден. Наименования из него не будут добавлены.")
        except json.JSONDecodeError:
            self.logger.error(f"Ошибка: Не удалось прочитать JSON-файл '{self.output_json_filepath}'. Проверьте его формат.")
        except Exception as e:
            self.logger.error(f"Произошла ошибка при загрузке или обработке '{self.output_json_filepath}': {e}")
        return article_to_name_map

    def process_kit_by_article(self, target_article: str) -> str: ## ИЗМЕНЕНО (асинхронность)
        """
        Находит элемент по Артикулу в kits.json и возвращает строку с содержимым его "Комплектации",
        включая порядковый номер каждого компонента и соответствующее наименование из output.json.
        Также включает "Наименование" основного изделия из kits.json.

        Args:
            target_article (str): Артикул, который нужно найти в kits.json.

        Returns:
            str: Форматированная строка с информацией о комплектации или сообщение об ошибке/отсутствии.
        """
        if not target_article or target_article.lower() == "n/a":
            self.logger.warning("Получен пустой или 'N/A' артикул для обработки комплектации. Пропускаем.")
            return "\n--- Информация о комплектации ---\nАртикул для комплектации не предоставлен.\n"

        self.logger.info(f"Начинаем обработку комплектации для артикула: '{target_article}'")
        output_buffer = []

        try:
            with open(self.kits_json_filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except FileNotFoundError:
            self.logger.error(f"Ошибка: Файл '{self.kits_json_filepath}' не найден.")
            return f"\n--- Информация о комплектации ---\nОшибка: Файл '{self.kits_json_filepath}' не найден.\n"
        except json.JSONDecodeError:
            self.logger.error(f"Ошибка: Не удалось прочитать JSON-файл '{self.kits_json_filepath}'. Проверьте его формат.")
            return f"\n--- Информация о комплектации ---\nОшибка: Некорректный формат JSON в файле '{self.kits_json_filepath}'.\n"
        except Exception as e:
            self.logger.error(f"Произошла ошибка при загрузке или обработке '{self.kits_json_filepath}': {e}")
            return f"\n--- Информация о комплектации ---\nПроизошла ошибка при загрузке '{self.kits_json_filepath}': {e}\n"

        found_item = None
        for item in data:
            if item.get('Артикул') == target_article:
                found_item = item
                break

        #output_buffer.append("\n--- Информация о комплектации ---\n")

        if found_item:
            self.logger.info(f"Элемент с Артикулом '{target_article}' найден в базе комплектов.")
            main_item_name = found_item.get('Наименование', 'Наименование не найдено')
            #output_buffer.append(f"Наименование изделия: {main_item_name}\n")
            output_buffer.append("\n--- Комплектация ---\n")
            print("")

            if 'Комплектация' in found_item and found_item['Комплектация']:
                for i, component in enumerate(found_item['Комплектация']):
                    if isinstance(component, list) and len(component) == 2:
                        component_article = component[0]
                        quantity = component[1]
                        component_name = self.article_to_name_map.get(component_article, "Наименование не найдено")
                        output_buffer.append(f"Артикул комплекта {i + 1}: {component_article}\n")
                        output_buffer.append(f"Наименование {i + 1}: {component_name}\n")
                        output_buffer.append(f"Количество: {quantity}\n")
                        output_buffer.append("\n")
                    else:
                        self.logger.warning(f"Предупреждение: Некорректный формат элемента комплектации: {component}")
                        output_buffer.append(f"Предупреждение: Некорректный формат элемента комплектации: {component}\n")
            else:
                self.logger.info("Графа 'Комплектация' отсутствует или пуста для данного элемента.")
                output_buffer.append("Графа 'Комплектация' отсутствует или пуста для данного элемента.\n")
        else:
            self.logger.info(f"Элемент с Артикулом '{target_article}' не найден в базе комплектов.\n")
            output_buffer.append(f"Элемент с Артикулом '{target_article}' не найден в базе комплектов.\n")
        
        return "".join(output_buffer)