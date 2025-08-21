import spacy
from spacy.pipeline import EntityRuler

article_patterns = [
    {"label": "ARTICLE", "pattern": [{"TEXT": {"REGEX": r"^[A-ZА-Я]{2,6}[0-9]{2,}[A-ZА-Я0-9]{0,5}$"}}]},
    {"label": "ARTICLE", "pattern": [{"TEXT": {"REGEX": r"^[A-ZА-Я0-9]+([\-–_×xх.,/:=+][A-ZА-Я0-9]{1,20}){1,6}$"}}]},
    {"label": "ARTICLE", "pattern": [{"TEXT": {"REGEX": r"\bарт(?:икул)?[-:\s]*[A-ZА-Я0-9\-\/_.]+"}}]},
    {"label": "ARTICLE", "pattern": [{"TEXT": {"REGEX": r"\bкод[-:\s]*[A-ZА-Я0-9\-\/_.]+"}}]},
]

# Загружаем обученную модель
nlp = spacy.load("my_ner_project_Article/model-best")

# Проверяем, что entity_ruler ещё не добавлен
if "entity_ruler" not in nlp.pipe_names:
    # Добавляем EntityRuler перед ner
    ruler = nlp.add_pipe("entity_ruler", before="ner")
    ruler.add_patterns(article_patterns)
else:
    # Если уже есть, просто получаем его и добавляем паттерны
    ruler = nlp.get_pipe("entity_ruler")
    ruler.add_patterns(article_patterns)

# Сохраняем обновленную модель
nlp.to_disk("my_ner_project_Article_with_ruler")

print("✅ Модель сохранена с встроенными паттернами (EntityRuler).")

