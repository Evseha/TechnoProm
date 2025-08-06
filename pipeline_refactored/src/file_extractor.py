# src/file_extractor.py ## Заглушка для класса (Лесков Е.)

class FileExtractorStub:
    """Заглушка для сервиса, который читает PDF/XLS/DOC."""
    def extract_positions(self, filepath: str) -> list[dict]:
        print(f"[DIR] Вызов FileExtractor для файла {filepath}...")
        # Имитируем результат, который вы показывали
        return [
            {"Наименование": "Лоток...", "код": "3526210"},
            {"Наименование": "Шпилька М8...", "код": "CM200801"},
            {"Наименование": "Неизвестный элемент...", "код": "UNKNOWN_CODE"}
        ]