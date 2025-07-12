# json_validator.py

import json

class JsonValidator:
    """
    Класс для валидации JSON-строк на соответствие ожидаемой схеме.
    """
    def __init__(self, expected_keys: set):
        self.expected_keys = expected_keys

    def validate_batch_json_output(self, json_string: str) -> tuple[bool, str]:
        """
        Валидирует JSON-строку, полученную от модели, на соответствие ожидаемому формату.
        Возвращает (True, "Сообщение об успехе") или (False, "Сообщение об ошибке").
        """
        if not json_string.strip(): 
            return False, "Получена пустая JSON-строка от модели."

        try:
            # Обертываем в [] для парсинга как списка, так как модель возвращает элементы без внешних []
            parsed_data = json.loads(f"[{json_string}]")

            if not isinstance(parsed_data, list):
                return False, f"Распарсенные данные не являются списком. Тип: {type(parsed_data)}"

            if not parsed_data: 
                # Это может быть корректно, если модель решила ничего не выводить
                return True, "Распарсенный JSON-список пуст (нет позиций), но синтаксически корректен."

            for item in parsed_data:
                if not isinstance(item, dict):
                    return False, f"Элемент в списке не является словарем. Тип: {type(item)}"

                item_keys = set(item.keys())
                
                extra_keys = item_keys - self.expected_keys
                if extra_keys:
                    return False, f"Обнаружены неожиданные/лишние ключи в JSON-объекте: {extra_keys}"
                
                missing_keys = self.expected_keys - item_keys
                if missing_keys:
                    return False, f"Отсутствуют ожидаемые ключи в JSON-объекте: {missing_keys}"

            return True, "JSON-вывод соответствует ожидаемой схеме."

        except json.JSONDecodeError as e:
            return False, f"Некорректный JSON-формат. Детали: {e}"
        except Exception as e:
            return False, f"Произошла непредвиденная ошибка во время валидации JSON: {e}"