# -*- coding: utf-8 -*-
from __future__ import annotations

"""
Консольное приложение для преобразования Excel:
<Исходный.xlsx> -> 'Metizy_complects.xlsx'

Использование:
    python app_metizy_complects.py [путь_к_исходному_файлу.xlsx]

Если путь не указан — берётся: 'Metizy_complects_sourse.xlsx'
"""

import argparse
import os
import sys
import pandas as pd


class MetizyTransformer:
    """
    Обёртка над исходной логикой из Google Colab.
    Реализация преобразования через метод Trasform(src_path_file_name).
    Все функции перенесены с минимальными изменениями.
    """

    def Trasform(self, src_path_file_name: str) -> str:
        if not os.path.isfile(src_path_file_name):
            raise FileNotFoundError(f"Не найден файл: {src_path_file_name}")

        # ===== исходные функции (перенесены как есть) =====================

        # функция обработки файла Metizy_complects_sourse.xlsx
        def get_comlects(path):
            # Возвращает датафрейм со столбцами:
            # Код, Артикул, Наименование, Комплекты
            # В поле Комплекты находятся кортежи с комплектующими в формате:
            # (Артикул, Количество), где Количество указано на 1 ед. изделия

            # ---- 1. Читаем файл «как есть», без заголовков
            raw = pd.read_excel(path, header=None)

            # ---- 2. Ищем индекс строки, где в первом столбце 'Код', а во втором 'Артикул'
            mask = (raw[0] == 'Код') & (raw[1] == 'Артикул')
            header_idx = raw.index[mask][0]           # номер нужной строки

            # ---- 3. Перечитываем файл, указав header=header_idx
            df = pd.read_excel(path, header=header_idx)     # готовый DataFrame

            # ---- 4. Базовые параметры ------------------------------------
            base_cols = ['Код', 'Артикул', 'Наименование']
            pair_start_col = 4        # 5-й столбец по счёту → индекс 4

            # ---- 5. Функция извлечения пар -------------------------------
            def extract_pairs(row) -> tuple:
                pairs = []
                for i in range(pair_start_col, len(row), 2):
                    art = row.iat[i]
                    qty = row.iat[i + 1] if i + 1 < len(row) else None
                    if pd.notna(art) and pd.notna(qty):
                        pairs.append((art, qty))          # сразу кортеж
                return tuple(pairs)                       # ← кортеж-из-кортежей

            # ---- 6. Формируем итоговый DataFrame -------------------------
            new_df = df[base_cols].copy()
            new_df['Комплектация'] = df.apply(extract_pairs, axis=1)

            # ---- 7. Оставляем строки с непустой комплектацией ------------
            new_df = new_df[new_df['Комплектация'].astype(bool)].copy()

            # ---- 8. Удаляем дубликаты ------------------------------------
            new_df = new_df.drop_duplicates().reset_index(drop=True)
            return new_df

        # Читаем и обрабатываем файл
        path = src_path_file_name
        new_df = get_comlects(path)

        # 9. строим словарь «артикул → комплектующие» ----------------------
        comp_map = dict(zip(new_df['Артикул'], new_df['Комплектация']))

        # 10. рекурсивный сбор всех вложений -------------------------------
        #     кортеж → (child_art, qty, parent_art, eff_qty)
        # -----------------------------------------------
        def all_components(parent_art: str,
                           mult: int = 1,
                           seen: set[str] | None = None) -> list[tuple]:
            """
            Возвращает список кортежей (child_art, qty, parent_art, eff_qty)
            для всех уровней вложенности одного корневого артикула.
            eff_qty — количество детали на ОДНУ единицу корня.
            """
            if seen is None:
                seen = set()
            if parent_art in seen:                      # защита от циклов
                return []
            seen.add(parent_art)

            out = []
            for child_art, qty in comp_map.get(parent_art, ()):
                eff_qty = qty * mult                   # ← учитываем родителей
                out.append((child_art, qty, parent_art, eff_qty))
                # рекурсивно уходим глубже, передавая новый множитель eff_qty
                out.extend(all_components(child_art, eff_qty, seen.copy()))
            return out

        # 11. формируем столбец «Комплектация_все» -------------------------
        new_df['Комплектация_все'] = new_df['Артикул'].apply(
            lambda art: tuple(all_components(art))
        )

        # ---12. Переименовываем исходный столбец --------------------------
        new_df = new_df.rename(columns={'Комплектация': 'Комплектация_исходная'})

        # ---13. Функция агрегации комплектующих ---------------------------
        # оставляем только уникальные вложенные артикулы, количество суммируем
        def aggregate_components(all_links: tuple) -> tuple:
            """
            Принимает кортеж связей (child_art, qty, parent_art)
            возвращает кортеж уникальных (child_art, Σqty).
            """
            totals = {}
            for child, _, _, eff_qty in all_links:          # parent_art не нужен
                totals[child] = totals.get(child, 0) + eff_qty
            # итог: кортеж, чтобы столбец оставался хэшируемым
            return tuple((child, qty) for child, qty in totals.items())

        # ---14. Строим новый столбец 'Комплектация' -----------------------
        new_df['Комплектация'] = new_df['Комплектация_все'].apply(aggregate_components)

        # сохраняем в Excel (имя по ТЗ)
        out_dir = os.path.dirname(os.path.abspath(src_path_file_name))
        out_path = os.path.join(out_dir, 'Metizy_complects.xlsx')
        new_df.to_excel(out_path, index=False)

        # сохраняем в JSON (как в исходнике — по желанию, оставляем закомментированным)
        # new_df.to_json('metizy.json', orient='records', force_ascii=False, indent=2)

        return out_path


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Преобразовать исходный Excel в 'Metizy_complects.xlsx' рядом с исходником."
    )
    p.add_argument(
        "src",
        nargs="?",
        default="Metizy_complects_sourse.xlsx",
        help="Путь к входному .xlsx (по умолчанию: МMetizy_complects_sourse.xlsx)",
    )
    return p.parse_args()


def main() -> None:
    args = _parse_args()
    transformer = MetizyTransformer()
    try:
        out_path = transformer.Trasform(args.src)
        print(f"Готово: {out_path}")
    except Exception as e:
        print(f"Ошибка: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
