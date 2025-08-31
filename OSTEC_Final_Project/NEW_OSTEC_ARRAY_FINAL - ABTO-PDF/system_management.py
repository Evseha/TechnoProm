
######################################### latest with авто-PDF

import gradio as gr
import sqlite3
import json
import re
import asyncio
import sys
import os
import tempfile
import shutil
import pandas as pd
from datetime import datetime
from typing import List, Dict
from auth_system import AuthSystem
from pdf_viewer import PDFViewer
from gemini_decoder import GeminiDecoder

from document_converter import DocumentConverter  
from ostec_catalog import OstecCatalogDB
ostec_db = OstecCatalogDB()
from competitors_catalog import competitors_db  # БД конкурентов
from price_extractor import PriceExtractor

# путь к mapper
mapper_path = os.path.join(os.path.dirname(__file__), 'mapper')
if mapper_path not in sys.path:
    sys.path.append(mapper_path)

try:
    
    from mapper import Mapper
    MAPPER_AVAILABLE = True
    print("✅ Mapper загружен из src.mapper")
except ImportError as e1:
    try:
        # импортировать напрямую из mapper.py
        import importlib.util
        mapper_file_path = os.path.join(mapper_path, 'mapper.py')
        spec = importlib.util.spec_from_file_location("mapper_module", mapper_file_path)
        mapper_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mapper_module)
        
        #  класс Mapper в файле
        if hasattr(mapper_module, 'Mapper'):
            Mapper = mapper_module.Mapper
            MAPPER_AVAILABLE = True
            print("✅ Mapper загружен напрямую из mapper.py")
        else:
            print(f"📋 Содержимое mapper.py: {dir(mapper_module)}")
            raise ImportError("Класс Mapper не найден в mapper.py")
            
    except Exception as e2:
        print(f"❌ Ошибка импорта mapper: {e1}, {e2}")
        MAPPER_AVAILABLE = False
        
        # Создать заглушку
        class Mapper:
            def __init__(self):
                print("⚠️ Используется заглушка Mapper")
            async def process_request(self, items):
                return "Mapper недоступен", []



class TextToJsonParser:
    """Класс для преобразования текстового результата Gemini в JSON формат для mapper"""
    
    @staticmethod
    def parse_gemini_text_to_json(text_result: str) -> List[Dict]:
        """
        Преобразует текстовый результат Gemini в JSON формат для mapper
        
        Ваш входной формат:
        "Шайба 10, ГОСТ 11371 гальван. цинк, ШМ-10-ГОСТ-ЭЦ, 100 штук"
        
        🔧 ИСПРАВЛЕНО: Выходной JSON формат для mapper с РУССКИМИ ключами:
        [{"наименование товара": "Шайба 10", "описание": "ГОСТ 11371 гальван. цинк", "код": "ШМ-10-ГОСТ-ЭЦ", "количество": 100}]
        """
        if not text_result or not text_result.strip():
            print("❌ Пустой текст для парсинга")
            return []
        
        json_items = []
        lines = text_result.strip().split('\n')
        
        print(f"🔍 Парсинг {len(lines)} строк из Gemini...")
        print(f"📋 Первая строка: '{lines[0] if lines else 'НЕТ СТРОК'}'")
        
        for i, line in enumerate(lines):
            line = line.strip()
            
            # Пропускаем пустые строки
            if not line:
                continue
                
            # Пропускаем слишком короткие строки
            if len(line) < 10:
                print(f"⚠️ Строка {i+1} слишком короткая: '{line}'")
                continue
            
            try:
                print(f"🔄 Обрабатываем строку {i+1}: '{line}'")
                
                # Разбираем строку
                item = TextToJsonParser._parse_single_line(line)
                if item:
                    json_items.append(item)
                    print(f"✅ Строка {i+1} успешно распарсена: {item['наименование товара']} (кол-во: {item['количество']})")
                else:
                    print(f"❌ Строка {i+1} не распарсена")
                    
            except Exception as e:
                print(f"❌ ОШИБКА парсинга строки {i+1} '{line}': {e}")
                
                # В случае ошибки добавляем как есть с РУССКИМИ ключами
                fallback_item = {
                    "наименование товара": line.split(',')[0].strip() if ',' in line else line,
                    "описание": "Ошибка парсинга",
                    "код": "",
                    "количество": 1
                }
                json_items.append(fallback_item)
                print(f"⚠️ Добавлен fallback элемент: {fallback_item['наименование товара']}")
        
        print(f"🎯 ИТОГО распознано: {len(json_items)} позиций из {len(lines)} строк")
        
        # Показываем что получилось
        if json_items:
            for i, item in enumerate(json_items[:3]):
                print(f"  {i+1}. {item['наименование товара']} | {item['описание']} | {item['код']} | {item['количество']}")
        
        return json_items
    
    
    
    @staticmethod
    def _parse_single_line(line: str) -> Dict:
        """
        Парсинг одной строки в словарь для mapper
        
        Ваш формат: "Шайба 10, ГОСТ 11371 гальван. цинк, ШМ-10-ГОСТ-ЭЦ, 100 штук"
        
        🔧 ИСПРАВЛЕНО: Mapper ожидает РУССКИЕ ключи:
        {
            "наименование товара": "Шайба 10",
            "описание": "ГОСТ 11371 гальван. цинк", 
            "код": "ШМ-10-ГОСТ-ЭЦ",
            "количество": 100
        }
        """
        print(f"    🔍 Парсинг: '{line}'")
        
        # Проверяем что строка содержит запятые
        if ',' not in line:
            print(f"    ❌ Нет запятых в строке")
            return {
                "наименование товара": line,
                "описание": "",
                "код": "",
                "количество": 1
            }
        
        # Разделяем по запятым
        parts = [part.strip() for part in line.split(',')]
        print(f"    📋 Разделено на {len(parts)} частей: {parts}")
        
        if len(parts) < 2:
            print(f"    ❌ Мало частей после разделения")
            return {
                "наименование товара": line,
                "описание": "",
                "код": "",
                "количество": 1
            }
        
        # Первая часть - название (Шайба 10)
        name = parts[0]
        print(f"    ✅ Название: '{name}'")
        
        # Инициализация переменных
        description_parts = []
        code = ""
        quantity = 1
        
        # Обрабатываем остальные части
        for j, part in enumerate(parts[1:], 1):
            part_lower = part.lower()
            print(f"    🔄 Часть {j}: '{part}' (нижний регистр: '{part_lower}')")
            
            # Проверяем на количество (содержит "штук")
            if "штук" in part_lower or "шт" in part_lower:
                # Извлекаем число из строки количества
                import re
                quantity_match = re.search(r'\d+', part)
                if quantity_match:
                    try:
                        quantity = int(quantity_match.group())
                        print(f"    ✅ Найдено количество: {quantity}")
                    except:
                        quantity = 1
                        print(f"    ⚠️ Ошибка парсинга количества, использую 1")
                else:
                    print(f"    ⚠️ Не найдено число в строке количества")
            
            # Проверяем на код (содержит дефисы)
            elif TextToJsonParser._looks_like_code(part):
                code = part
                print(f"    ✅ Найден код: '{code}'")
            
            # Остальное - описание
            else:
                description_parts.append(part)
                print(f"    ✅ Добавлено в описание: '{part}'")
        
        description = ', '.join(description_parts).strip()
        print(f"    ✅ Итоговое описание: '{description}'")
        
        # 🔥ИСПОЛЬЗУЕМ РУССКИЕ КЛЮЧИ для mapper
        result = {
            "наименование товара": name,
            "описание": description,
            "код": code,
            "количество": quantity
        }
        
        print(f"    🎯 РЕЗУЛЬТАТ (РУССКИЕ КЛЮЧИ): {result}")
        return result
        
    @staticmethod
    def _looks_like_code(text: str) -> bool:
        """Проверяет, похож ли текст на код изделия"""
        if not text:
            return False
        
        
        # Коды содержат дефисы, буквы (в том числе кириллицу)
        has_dash = '-' in text
        has_cyrillic = any(ord(c) >= 1040 and ord(c) <= 1103 for c in text)  # Кириллица
        has_digits = any(c.isdigit() for c in text)
        has_letters = any(c.isalpha() for c in text)
        
        # Код должен содержать дефисы и буквы/цифры
        is_code = has_dash and (has_letters or has_digits)
        
        if is_code:
            print(f"    🔍 '{text}' определен как код (дефисы: {has_dash}, буквы: {has_letters}, цифры: {has_digits}, кириллица: {has_cyrillic})")
        else:
            print(f"    ❌ '{text}' НЕ код (дефисы: {has_dash}, буквы: {has_letters}, цифры: {has_digits})")
        
        return is_code


class LoginInterface:
    """Класс для интерфейса входа в систему"""
    
    def __init__(self, auth_system: AuthSystem):
        self.auth_system = auth_system
        self.current_user = None
    
    def create_login_interface(self):
        """Создание интерфейса входа"""
        with gr.Column():
            gr.Markdown("## 🔐 Авторизация в системе")
            gr.Markdown("*Войдите в систему для доступа к функциям обработки файлов и результатам*")
            
            username_input = gr.Textbox(
                label="👤 Имя пользователя",
                placeholder="Введите ваше имя пользователя"
            )
            password_input = gr.Textbox(
                label="🔑 Пароль",
                placeholder="Введите пароль",
                type="password"
            )
            
            login_btn = gr.Button("🚀 Войти в систему", variant="primary")
            
            # Красивое поле для результата входа
            login_result = gr.Textbox(
                label="Результат входа",
                lines=3,
                interactive=False,
                show_copy_button=False
            )
            
            # Скрытые состояния для передачи данных пользователя
            user_state = gr.State(None)
            login_success_state = gr.State(False)
            
            login_btn.click(
                fn=self.handle_login,
                inputs=[username_input, password_input],
                outputs=[login_result, user_state, login_success_state]
            )
            
            return user_state, login_success_state
    
    def handle_login(self, username, password):
        """Обработка входа пользователя"""
        success, message, user_data = self.auth_system.login_user(username, password)
        
        if success:
            return message, user_data, True
        else:
            return message, None, False


class AdminAccessInterface:
    """Класс для интерфейса административного доступа"""
    
    def __init__(self, auth_system: AuthSystem):
        self.auth_system = auth_system
    
    def create_admin_access_interface(self):
        """Создание интерфейса административного доступа"""
        with gr.Column():
            gr.Markdown("## 🔑 Административный доступ")
            gr.Markdown("*Для доступа к функциям регистрации, сброса паролей и администрирования*")
            
            # Ввод ключа администратора
            admin_key_input = gr.Textbox(
                label="🔐 Ключ административного доступа",
                placeholder="Введите ключ доступа администратора",
                type="password"
            )
            verify_admin_btn = gr.Button("🔓 Получить административный доступ", variant="primary")
            
            # Красивое поле для статуса доступа
            admin_status = gr.Textbox(
                label="Статус доступа",
                lines=2,
                interactive=False,
                show_copy_button=False
            )
            
            # Кнопка выхода из админ-режима (изначально скрыта)
            logout_admin_btn = gr.Button("🚪 Выйти из админ-режима", variant="stop", visible=False)
            
            # Скрытые состояния
            admin_mode = gr.State(False)
            current_admin = gr.State("")
            
            # Административные вкладки (изначально скрыты)
            admin_tabs = gr.Tabs(visible=False)
            with admin_tabs:
                # Вкладка регистрации
                with gr.Tab("📝 Регистрация"):
                    self.create_registration_tab()
                
                # Вкладка сброса пароля
                with gr.Tab("🔄 Сброс пароля"):
                    self.create_password_reset_tab()
                
                # Вкладка администрирования
                with gr.Tab("⚙️ Администрирование"):
                    self.create_admin_management_tab()
            
            # Обработчик проверки административного доступа
            verify_admin_btn.click(
                fn=self.verify_admin_access,
                inputs=[admin_key_input],
                outputs=[admin_status, admin_tabs, logout_admin_btn, admin_mode, current_admin, verify_admin_btn, admin_key_input]
            )
            
            # Обработчик выхода из админ-режима
            logout_admin_btn.click(
                fn=self.logout_admin,
                outputs=[admin_status, admin_tabs, logout_admin_btn, admin_mode, current_admin, verify_admin_btn, admin_key_input]
            )
    
    def verify_admin_access(self, admin_key):
        """Проверка административного доступа"""
        if admin_key == self.auth_system.admin_access_key:
            admin_username = f"admin_{datetime.now().strftime('%H%M%S')}"
            self.auth_system.authorized_admins.add(admin_username)
            
            return (
                "✅ Административный доступ предоставлен",  # admin_status
                gr.update(visible=True),   # admin_tabs - показать
                gr.update(visible=True),   # logout_admin_btn - показать
                True,                      # admin_mode
                admin_username,            # current_admin
                gr.update(visible=False),  # verify_admin_btn - скрыть
                gr.update(visible=False)   # admin_key_input - скрыть
            )
        else:
            return (
                "❌ Неверный ключ доступа",
                gr.update(visible=False),  # admin_tabs - скрыть
                gr.update(visible=False),  # logout_admin_btn - скрыть
                False,                     # admin_mode
                "",                        # current_admin
                gr.update(visible=True),   # verify_admin_btn - показать
                gr.update(visible=True)    # admin_key_input - показать
            )
    
    def logout_admin(self):
        """Выход из админ-режима"""
        return (
            "🚪 Вы вышли из админ-режима",  # admin_status
            gr.update(visible=False),       # admin_tabs - скрыть
            gr.update(visible=False),       # logout_admin_btn - скрыть
            False,                          # admin_mode
            "",                             # current_admin
            gr.update(visible=True),        # verify_admin_btn - показать
            gr.update(visible=True, value="")  # admin_key_input - показать и очистить
        )
    
    def create_registration_tab(self):
        """Создание вкладки регистрации"""
        with gr.Column():
            gr.Markdown("### 👤 Создание нового пользователя")
            
            reg_username = gr.Textbox(label="👤 Имя пользователя", placeholder="username")
            reg_email = gr.Textbox(label="📧 Email", placeholder="user@example.com")
            reg_password = gr.Textbox(label="🔑 Пароль", placeholder="минимум 6 символов", type="password")
            reg_confirm_password = gr.Textbox(label="🔑 Подтвердите пароль", type="password")
            reg_role = gr.Radio(
                choices=[("👤 User - обычный пользователь", "user"), ("👑 Admin - администратор", "admin")],
                label="🔰 Роль пользователя",
                value="user"
            )
            
            register_btn = gr.Button("✨ Зарегистрировать", variant="primary")
            
            # Красивое поле для результата регистрации
            register_result = gr.Textbox(
                label="Результат регистрации",
                lines=4,
                interactive=False,
                show_copy_button=True
            )
            
            register_btn.click(
                fn=self.auth_system.register_user,
                inputs=[reg_username, reg_email, reg_password, reg_confirm_password, reg_role],
                outputs=[register_result]
            )
    
    def create_password_reset_tab(self):
        """Создание вкладки сброса пароля"""
        with gr.Column():
            gr.Markdown("### 🔄 Сброс пароля")
            
            # Генерация токена
            with gr.Row():
                with gr.Column():
                    gr.Markdown("#### 1️⃣ Генерация токена")
                    reset_email = gr.Textbox(label="📧 Email для сброса")
                    generate_token_btn = gr.Button("🔑 Генерировать токен", size="md")
                    
                    # Красивое поле для результата генерации токена
                    token_result = gr.Textbox(
                        label="Результат генерации",
                        lines=6,
                        interactive=False,
                        show_copy_button=True
                    )
                
                with gr.Column():
                    gr.Markdown("#### 2️⃣ Сброс пароля")
                    reset_token = gr.Textbox(label="🔑 Токен сброса")
                    new_password = gr.Textbox(label="🔑 Новый пароль", type="password")
                    new_confirm_password = gr.Textbox(label="🔑 Подтвердите новый пароль", type="password")
                    reset_password_btn = gr.Button("✅ Сбросить пароль", variant="primary")
                    
                    # Красивое поле для результата сброса
                    reset_result = gr.Textbox(
                        label="Результат сброса",
                        lines=3,
                        interactive=False,
                        show_copy_button=True
                    )
            
            # Обработчики
            generate_token_btn.click(
                fn=self.auth_system.generate_reset_token,
                inputs=[reset_email],
                outputs=[token_result]
            )
            
            reset_password_btn.click(
                fn=self.auth_system.reset_password,
                inputs=[reset_token, new_password, new_confirm_password],
                outputs=[reset_result]
            )
    
    def create_admin_management_tab(self):
        """Создание вкладки администрирования с красивым дизайном"""
        with gr.Column():
            gr.Markdown("### ⚙️ Управление пользователями")
            
            # Разделение на две колонки как на фото
            with gr.Row():
                # Левая колонка - Информация
                with gr.Column(scale=1):
                    gr.Markdown("#### 📊 Информация")
                    
                    # Кнопки информации
                    stats_btn = gr.Button("📊 Показать статистику", size="md")
                    users_list_btn = gr.Button("👥 Список пользователей", size="md")
                    
                    # Красивое поле для отображения информации
                    info_display = gr.Textbox(
                        label="Информация",
                        lines=10,
                        max_lines=15,
                        interactive=False,
                        show_copy_button=True
                    )
                
                # Правая колонка - Действия
                with gr.Column(scale=1):
                    gr.Markdown("#### ⚙️ Действия")
                    
                    # Поле для ввода имени пользователя
                    manage_username = gr.Textbox(
                        label="Имя пользователя",
                        placeholder="username"
                    )
                    
                    # Кнопки действий
                    toggle_status_btn = gr.Button("🔄 Активировать/Деактивировать", size="md")
                    delete_user_btn = gr.Button("🗑️ Удалить пользователя", variant="stop", size="md")
                    
                    # # Скрытые кнопки подтверждения удаления
                    # with gr.Row(visible=False) as confirmation_row:
                    #     confirm_delete_btn = gr.Button("✅ ДА, удалить", variant="stop", size="md")
                    #     cancel_delete_btn = gr.Button("❌ НЕТ, отменить", size="md")
                    
                    # Красивое поле для результатов действий
                    action_result = gr.Textbox(
                        label="Результат действий",
                        lines=5,
                        max_lines=10,
                        interactive=False,
                        show_copy_button=True
                    )
                    
                    # Скрытые кнопки подтверждения удаления
                    with gr.Row(visible=False) as confirmation_row:
                        confirm_delete_btn = gr.Button("✅ ДА, удалить", variant="stop", size="md")
                        cancel_delete_btn = gr.Button("❌ НЕТ, отменить", size="md")
                    
                    
                    # Скрытое состояние для хранения имени пользователя для удаления
                    username_to_delete = gr.State("")
            
            # Обработчики для информационных кнопок
            stats_btn.click(
                fn=self.auth_system.get_system_stats,
                outputs=[info_display]
            )
            
            users_list_btn.click(
                fn=self.auth_system.get_users_list,
                outputs=[info_display]
            )
            
            # Обработчик для кнопки активации/деактивации
            toggle_status_btn.click(
                fn=self.auth_system.toggle_user_status,
                inputs=[manage_username],
                outputs=[action_result]
            )
            
            # Обработчик для первого этапа удаления - показать подтверждение
            delete_user_btn.click(
                fn=self.show_delete_confirmation,
                inputs=[manage_username],
                outputs=[action_result, confirmation_row, username_to_delete]
            )
            
            # Обработчик для подтверждения удаления
            confirm_delete_btn.click(
                fn=self.confirm_delete_user,
                inputs=[username_to_delete],
                outputs=[action_result, confirmation_row]
            )
            
            # Обработчик для отмены удаления
            cancel_delete_btn.click(
                fn=self.cancel_delete_user,
                outputs=[action_result, confirmation_row]
            )
    
    def show_delete_confirmation(self, username):
        """Показать подтверждение удаления пользователя"""
        if not username:
            return "❌ Введите имя пользователя для удаления", gr.update(visible=False), ""
        
        # Проверяем, существует ли пользователь
        try:
            conn = sqlite3.connect('users.db')
            cursor = conn.cursor()
            
            cursor.execute("SELECT username, role FROM users WHERE username = ?", (username,))
            result = cursor.fetchone()
            conn.close()
            
            if not result:
                return "❌ Пользователь не найден", gr.update(visible=False), ""
            
            db_username, role = result
            role_text = "Администратор" if role == "admin" else "Пользователь"
            
            confirmation_message = f"⚠️ ВНИМАНИЕ! Вы действительно хотите удалить {role_text.lower()}а '{db_username}' из системы?\n\nЭто действие необратимо!"
            
            return confirmation_message, gr.update(visible=True), username
            
        except Exception as e:
            return f"❌ Ошибка при проверке пользователя: {str(e)}", gr.update(visible=False), ""
    
    def confirm_delete_user(self, username):
        """Подтвердить удаление пользователя"""
        if not username:
            return "❌ Ошибка: имя пользователя не определено", gr.update(visible=False)
        
        # Выполняем удаление
        result = self.auth_system.delete_user(username)
        return result, gr.update(visible=False)
    
    def cancel_delete_user(self):
        """Отменить удаление пользователя"""
        return "✅ Удаление отменено", gr.update(visible=False)


class FileProcessingInterface:
    """Класс для интерфейса обработки файлов - СОХРАНЯЕТ В БД КОНКУРЕНТОВ"""
    
    def __init__(self):
        self.pdf_viewer = PDFViewer()
        self.gemini_decoder = GeminiDecoder()
        self.processed_data = None  # Хранение результатов обработки
        self.document_converter = DocumentConverter()
    
    def create_interface(self):
        """Создание интерфейса обработки файлов"""
        with gr.Column():
            # gr.Markdown("## 🤖 Обработка файлов Конкурента")
            gr.Markdown("## 🤖 Обработка документов Конкурента")
            gr.Markdown("*Автоматическая конвертация Excel, Word, PowerPoint, csv, txt в PDF с последующей обработкой*")
                        
            
            # Кнопка выхода из системы
            logout_btn = gr.Button("🚪 Выйти из системы", variant="stop", size="md")
            
            # Основной интерфейс загрузки и обработки
            with gr.Row():
                # Левая колонка - загрузка PDF
                with gr.Column(scale=1):
                    # gr.Markdown("### 📁 Загрузка и просмотр PDF")
                    gr.Markdown("### 📁 Загрузка документов (авто-PDF)")
                    
                    
                    file_upload = gr.File(
                        label="Выберите документ (автоконвертация в PDF)",
                        file_types=[".pdf", ".xlsx", ".xls", ".doc", ".docx", ".pptx", ".txt", ".csv"]
                    )
                                        
                    file_info = gr.Textbox(
                        label="Информация о файле",
                        lines=2,
                        interactive=False
                    )
                
                # Правая колонка - API ключ
                with gr.Column(scale=1):
                    gr.Markdown("### 🔑 API ключ Gemini")
                    
                    api_key_input = gr.Textbox(
                        label="Google API Key",
                        placeholder="Введите ваш API ключ Gemini",
                        type="password"
                    )
                    
                    test_api_btn = gr.Button("🧪 Тест API", variant="secondary")
                    
                    api_status = gr.Textbox(
                        label="Статус API",
                        lines=2,
                        interactive=False
                    )
            
            # PDF просмотрщик
            with gr.Row():
                # Левая колонка - компактная консоль управления
                with gr.Column(scale=1):
                    gr.Markdown("#### 🎮 Управление")
                    
                    # Компактная навигация с надписями
                    with gr.Row():
                        
                        next_btn = gr.Button("Следующая ➡", scale=1)
                        prev_btn = gr.Button("⬅ Предыдущая", scale=1)
                        
                        page_slider = gr.Slider(
                            minimum=1,
                            maximum=1,
                            step=1,
                            value=1,
                            label="Страница",
                            show_label=False
                        )
                        
                    
                    # Компактные кнопки поворота с надписями НА кнопках
                    gr.Markdown("#### 🔄 Повороты:")
                    with gr.Row():
                        rotate_left_btn = gr.Button("↺ Влево", scale=1)
                        rotate_right_btn = gr.Button("↻ Вправо", scale=1) 
                        reset_rotation_btn = gr.Button("🔄 Сброс", scale=1)
                
                # Правая колонка - увеличенное отображение страницы
                with gr.Column(scale=3):
                    current_page_image = gr.Image(
                        label="PDF страница",
                        type="pil",
                        interactive=False,
                        height=600
                    )
            
            # Выбор страниц для обработки
            gr.Markdown("### 📄 Выбор страниц для обработки")
            
            processing_mode = gr.Radio(
                choices=[
                    ("Текущая страница", "current"),
                    ("Все страницы", "all"), 
                    ("Выбранные в галерее", "selected"),
                    ("Указать вручную", "manual")
                ],
                label="Режим обработки",
                value="current"
            )
            
            manual_pages_input = gr.Textbox(
                label="Номера страниц (через запятую)",
                placeholder="Например: 1,3,5-7,10",
                visible=False
            )
            
            selected_pages_display = gr.Textbox(
                label="Выбранные страницы",
                value="Выбрано страниц: 0",
                lines=2,
                interactive=False
            )
            
            # Компактная галерея страниц
            gr.Markdown("### 📄 Галерея страниц")
            
            with gr.Row():
                select_all_btn = gr.Button("✅ Все", size="sm", scale=1)
                clear_selection_btn = gr.Button("❌ Очистить", size="sm", scale=1)
                show_rotations_btn = gr.Button("🔄 Повороты", size="sm", scale=1)
            
            pages_gallery = gr.Gallery(
                label="Кликните для выбора/отмены",
                show_label=True,
                columns=6,
                rows=3,
                height=400,
                allow_preview=False,
                interactive=True
            )
            
            # Кнопка обработки
            process_pdf_btn = gr.Button("📊 Обработать PDF", variant="primary", size="lg")
            
            # Результат обработки
            gr.Markdown("### 📊 Результат обработки")
            
            processing_result = gr.Textbox(
                label="Результат обработки Gemini",
                lines=15,
                max_lines=25,
                interactive=False,
                show_copy_button=True
            )
            
            # Скрытые состояния
            current_page_state = gr.State(1)
            selected_pages_state = gr.State([])
            pdf_loaded_state = gr.State(False)
            processed_data_state = gr.State(None)  # Для хранения обработанных данных
            
            # Обработчики событий
            self._setup_event_handlers(
                file_upload, file_info, current_page_image, page_slider,
                pages_gallery, pdf_loaded_state, current_page_state,
                selected_pages_state, selected_pages_display,
                api_key_input, api_status, test_api_btn,
                prev_btn, next_btn, rotate_left_btn, rotate_right_btn,
                reset_rotation_btn, processing_mode, manual_pages_input,
                select_all_btn, clear_selection_btn, show_rotations_btn,
                process_pdf_btn, processing_result, processed_data_state
            )
            
            return logout_btn, processed_data_state
    
    def _setup_event_handlers(self, file_upload, file_info, current_page_image, 
                             page_slider, pages_gallery, pdf_loaded_state,
                             current_page_state, selected_pages_state, 
                             selected_pages_display, api_key_input, api_status,
                             test_api_btn, prev_btn, next_btn, rotate_left_btn,
                             rotate_right_btn, reset_rotation_btn, processing_mode,
                             manual_pages_input, select_all_btn, clear_selection_btn,
                             show_rotations_btn, process_pdf_btn, processing_result, 
                             processed_data_state):
        """Настройка обработчиков событий"""
        
        
        
        file_upload.change(
            fn=self.handle_universal_file_upload,
            inputs=[file_upload],
            outputs=[current_page_image, file_info, current_page_state, page_slider, pages_gallery, pdf_loaded_state]
        )
        
        # Тестирование API
        test_api_btn.click(
            fn=self.test_gemini_api,
            inputs=[api_key_input],
            outputs=[api_status]
        )
        
        # Навигация
        page_slider.change(
            fn=self.navigate_to_page_with_update,
            inputs=[page_slider, processing_mode, selected_pages_state],
            outputs=[current_page_image, file_info, current_page_state, selected_pages_display]
        )
        
        prev_btn.click(
            fn=self.previous_page_with_update,
            inputs=[current_page_state, processing_mode, selected_pages_state],
            outputs=[current_page_image, file_info, current_page_state, page_slider, selected_pages_display]
        )
        
        next_btn.click(
            fn=self.next_page_with_update,
            inputs=[current_page_state, processing_mode, selected_pages_state],
            outputs=[current_page_image, file_info, current_page_state, page_slider, selected_pages_display]
        )
        
        # Повороты
        rotate_left_btn.click(
            fn=self.rotate_page_left,
            inputs=[current_page_state],
            outputs=[current_page_image, file_info, pages_gallery]
        )
        
        rotate_right_btn.click(
            fn=self.rotate_page_right,
            inputs=[current_page_state],
            outputs=[current_page_image, file_info, pages_gallery]
        )
        
        reset_rotation_btn.click(
            fn=self.reset_page_rotation,
            inputs=[current_page_state],
            outputs=[current_page_image, file_info, pages_gallery]
        )
        
        # Режим обработки
        processing_mode.change(
            fn=self.update_processing_mode,
            inputs=[processing_mode, current_page_state, selected_pages_state, manual_pages_input],
            outputs=[manual_pages_input, selected_pages_display]
        )
        
        # Обновление при изменении ручного ввода
        manual_pages_input.change(
            fn=self.update_manual_pages_display,
            inputs=[manual_pages_input, processing_mode],
            outputs=[selected_pages_display]
        )
        
        # Выбор страниц
        select_all_btn.click(
            fn=self.select_all_pages,
            outputs=[selected_pages_state, selected_pages_display, pages_gallery]
        )
        
        clear_selection_btn.click(
            fn=self.clear_page_selection,
            outputs=[selected_pages_state, selected_pages_display, pages_gallery]
        )
        
        show_rotations_btn.click(
            fn=self.show_rotation_info,
            outputs=[file_info]
        )
        
        pages_gallery.select(
            fn=self.toggle_page_selection,
            inputs=[selected_pages_state],
            outputs=[selected_pages_state, selected_pages_display, pages_gallery]
        )
        
        # 🔧 ИСПРАВЛЕННАЯ обработка PDF - сохранение в БД КОНКУРЕНТОВ
        process_pdf_btn.click(
            fn=self.process_pdf_file_with_competitors_save,
            inputs=[api_key_input, processing_mode, current_page_state, selected_pages_state, manual_pages_input],
            outputs=[processing_result, processed_data_state]
        )
    
    # 🔧 НОВЫЙ МЕТОД - сохранение в БД конкурентов
    def process_pdf_file_with_competitors_save(self, api_key, processing_mode, current_page, selected_pages, manual_pages_input):
        """Обработка PDF файла с сохранением в БД КОНКУРЕНТОВ"""
        if not self.pdf_viewer.current_pdf_path:
            return "❌ Сначала загрузите PDF файл", None
        
        if not api_key:
            return "❌ Введите API ключ Gemini", None
        
        pages_to_process = None
        processing_info = ""
        
        if processing_mode == "current":
            pages_to_process = [current_page]
            processing_info = f"🔄 Обрабатывается текущая страница: {current_page}"
        elif processing_mode == "all":
            pages_to_process = None
            processing_info = f"🔄 Обрабатываются все страницы: 1-{self.pdf_viewer.total_pages}"
        elif processing_mode == "selected":
            if not selected_pages:
                return "❌ Не выбраны страницы для обработки", None
            pages_to_process = selected_pages
            pages_str = ", ".join(map(str, sorted(selected_pages)))
            processing_info = f"🔄 Обрабатываются выбранные страницы: {pages_str}"
        elif processing_mode == "manual":
            pages_to_process = self.parse_manual_pages(manual_pages_input)
            if not pages_to_process:
                return "❌ Некорректно указаны номера страниц", None
            pages_str = ", ".join(map(str, pages_to_process))
            processing_info = f"🔄 Обрабатываются указанные страницы: {pages_str}"
        
        success, status, result = self.gemini_decoder.process_file(
            self.pdf_viewer.current_pdf_path,
            api_key,
            pages_to_process,
            self.pdf_viewer.page_rotations
        )
        
        if success:
            print(f"✅ Gemini успешно обработал PDF")
            
            # Парсим текстовый результат в JSON
            json_data = TextToJsonParser.parse_gemini_text_to_json(result)
            if not json_data:
                json_data = []
            
            print(f"🔍 Распарсено {len(json_data)} позиций")
            
            if json_data and len(json_data) > 0:
                # 🗄️ СОХРАНЯЕМ В БД КОНКУРЕНТОВ (НЕ В OSTEC!)
                pdf_filename = os.path.basename(self.pdf_viewer.current_pdf_path)
                session_id = competitors_db.save_processed_items(
                    json_data, 
                    company_name="Конкурент", 
                    source_file=pdf_filename
                )
                
                if session_id:
                    print(f"💾 Данные конкурента сохранены в competitors_catalog.db: {session_id}")
                    response_message = f"{processing_info}\n\n✅ {status}\n\n💾 Данные конкурента сохранены: {len(json_data)} позиций\n📊 БД: competitors_catalog.db\n📁 Сессия: {session_id}\n\n📊 РЕЗУЛЬТАТ:\n{result}"
                else:
                    print("❌ Ошибка сохранения в БД конкурентов")
                    response_message = f"{processing_info}\n\n✅ {status}\n\n⚠️ Ошибка сохранения в БД конкурентов\n\n📊 РЕЗУЛЬТАТ:\n{result}"
            else:
                print("❌ Нет данных для сохранения")
                response_message = f"{processing_info}\n\n✅ {status}\n\n❌ Не удалось распарсить данные\n\n📊 РЕЗУЛЬТАТ:\n{result}"
            
            return response_message, json_data
        else:
            return f"{processing_info}\n\n❌ {status}", None
    
    
    def handle_universal_file_upload(self, uploaded_file):
        """Универсальный обработчик с конвертацией в PDF"""
        if uploaded_file is None:
            return None, "Файл не выбран", 1, gr.update(maximum=1, value=1), [], False
        
        try:
            # Конвертируем любой файл в PDF
            print(f"Конвертируем файл: {uploaded_file.name}")
            pdf_path = self.document_converter.convert(uploaded_file.name)
            
            if pdf_path and os.path.exists(pdf_path):
                print(f"Файл сконвертирован в PDF: {pdf_path}")
                
                # Создаем временный объект файла для PDFViewer
                class TempFile:
                    def __init__(self, path):
                        self.name = path
                
                temp_pdf = TempFile(pdf_path)
                
                # Используем только PDF viewer
                page_image, info, current_page, slider_update = self.pdf_viewer.load_pdf(temp_pdf)
                thumbnails = self.pdf_viewer.generate_thumbnails()
                
                # Обновляем информацию о том что файл был сконвертирован
                original_ext = os.path.splitext(uploaded_file.name)[1].upper()
                converted_info = f"{info} (сконвертирован из {original_ext})"
                
                return page_image, converted_info, current_page, slider_update, thumbnails, True
            else:
                return None, "Ошибка конвертации файла", 1, gr.update(maximum=1, value=1), [], False
                
        except Exception as e:
            print(f"Ошибка конвертации: {e}")
            return None, f"Ошибка конвертации: {str(e)}", 1, gr.update(maximum=1, value=1), [], False
        
    def test_gemini_api(self, api_key):
        if not api_key:
            return "❌ Введите API ключ"
        success, message = self.gemini_decoder.test_connection(api_key)
        return message
    
    def navigate_to_page_with_update(self, page_num, processing_mode, selected_pages):
        page_image, info = self.pdf_viewer.navigate_page(page_num)
        _, display_text = self.update_processing_mode(processing_mode, page_num, selected_pages)
        return page_image, info, page_num, display_text
    
    def previous_page_with_update(self, current_page, processing_mode, selected_pages):
        new_page = max(1, current_page - 1)
        page_image, info = self.pdf_viewer.navigate_page(new_page)
        _, display_text = self.update_processing_mode(processing_mode, new_page, selected_pages)
        return page_image, info, new_page, gr.update(value=new_page), display_text
    
    def next_page_with_update(self, current_page, processing_mode, selected_pages):
        new_page = min(self.pdf_viewer.total_pages, current_page + 1)
        page_image, info = self.pdf_viewer.navigate_page(new_page)
        _, display_text = self.update_processing_mode(processing_mode, new_page, selected_pages)
        return page_image, info, new_page, gr.update(value=new_page), display_text
    
    def rotate_page_left(self, current_page):
        page_image, info = self.pdf_viewer.rotate_page(current_page, clockwise=False)
        thumbnails = self.pdf_viewer.generate_thumbnails()
        return page_image, info, thumbnails
    
    def rotate_page_right(self, current_page):
        page_image, info = self.pdf_viewer.rotate_page(current_page, clockwise=True)
        thumbnails = self.pdf_viewer.generate_thumbnails()
        return page_image, info, thumbnails
    
    def reset_page_rotation(self, current_page):
        page_image, info = self.pdf_viewer.reset_page_rotation(current_page)
        thumbnails = self.pdf_viewer.generate_thumbnails()
        return page_image, info, thumbnails
    
    def update_processing_mode(self, mode, current_page, selected_pages, manual_input=""):
        """Обновление режима обработки с отображением выбранных страниц"""
        manual_visible = (mode == "manual")
        
        # Формируем текст отображения в зависимости от режима
        if mode == "current":
            display_text = f"Текущая страница: {current_page}"
        elif mode == "all":
            display_text = f"Все страницы: 1-{self.pdf_viewer.total_pages if self.pdf_viewer.total_pages > 0 else 1}"
        elif mode == "selected":
            if selected_pages:
                pages_str = ", ".join(map(str, sorted(selected_pages)))
                display_text = f"Выбранные страницы: {len(selected_pages)} ({pages_str})"
            else:
                display_text = "Выбрано страниц: 0"
        else:  # manual
            if manual_input:
                parsed_pages = self.parse_manual_pages(manual_input)
                if parsed_pages:
                    pages_str = ", ".join(map(str, parsed_pages))
                    display_text = f"Указанные страницы: {pages_str}"
                else:
                    display_text = "Некорректный ввод страниц"
            else:
                display_text = "Укажите страницы вручную"
        
        return gr.update(visible=manual_visible), display_text
    
    def update_manual_pages_display(self, manual_input, mode):
        """Обновление отображения при изменении ручного ввода"""
        if mode != "manual":
            return "Режим не активен"
        
        if not manual_input:
            return "Укажите страницы вручную"
        
        parsed_pages = self.parse_manual_pages(manual_input)
        if parsed_pages:
            pages_str = ", ".join(map(str, parsed_pages))
            return f"Указанные страницы: {pages_str} (всего: {len(parsed_pages)})"
        else:
            return "❌ Некорректный ввод страниц"
    
    def select_all_pages(self):
        selected = self.pdf_viewer.select_all_pages()
        thumbnails = self.pdf_viewer.generate_thumbnails()
        if selected:
            pages_str = ", ".join(map(str, sorted(selected)))
            display_text = f"Выбрано страниц: {len(selected)} ({pages_str})"
        else:
            display_text = "Выбрано страниц: 0"
        return selected, display_text, thumbnails
    
    def clear_page_selection(self):
        selected = self.pdf_viewer.clear_selection()
        thumbnails = self.pdf_viewer.generate_thumbnails()
        display_text = "Выбрано страниц: 0"
        return selected, display_text, thumbnails
    
    def show_rotation_info(self):
        return self.pdf_viewer.get_rotation_info()
    
    def toggle_page_selection(self, selected_pages, evt: gr.SelectData):
        if evt.index is not None:
            page_num = evt.index + 1
            selected = self.pdf_viewer.toggle_page_selection(page_num)
            thumbnails = self.pdf_viewer.generate_thumbnails()
            if selected:
                pages_str = ", ".join(map(str, sorted(selected)))
                display_text = f"Выбрано страниц: {len(selected)} ({pages_str})"
            else:
                display_text = "Выбрано страниц: 0"
            return selected, display_text, thumbnails
        
        # Если нет выбора, показываем текущее состояние
        if selected_pages:
            pages_str = ", ".join(map(str, sorted(selected_pages)))
            display_text = f"Выбрано страниц: {len(selected_pages)} ({pages_str})"
        else:
            display_text = "Выбрано страниц: 0"
        return selected_pages, display_text, []
    
    def parse_manual_pages(self, manual_input):
        if not manual_input:
            return []
        
        pages = []
        parts = manual_input.split(',')
        
        for part in parts:
            part = part.strip()
            if '-' in part:
                try:
                    start, end = map(int, part.split('-'))
                    pages.extend(range(start, end + 1))
                except:
                    continue
            else:
                try:
                    pages.append(int(part))
                except:
                    continue
        
        valid_pages = [p for p in pages if 1 <= p <= self.pdf_viewer.total_pages]
        return sorted(list(set(valid_pages)))


class PriceExtractorInterface:
    """Класс для интерфейса обработки прайс-листов - СОХРАНЯЕТ В БД OSTEC"""
    
    def __init__(self):
        self.price_extractor = None
        self.current_file_path = None
        self.processing_results = None
    
    def create_interface(self):
        """Создание интерфейса обработки прайс-листов"""
        with gr.Column():
            gr.Markdown("## 📊 Обработка прайс-листов")
            gr.Markdown("*Профессиональная обработка прайс-листов с помощью ИИ*")
            
            # Кнопка выхода из системы
            logout_btn = gr.Button("🚪 Выйти из системы", variant="stop", size="md")
            
            with gr.Row():
                # Левая колонка - Загрузка и обработка
                with gr.Column(scale=1):
                    gr.Markdown("### 📁 Загрузка файла")
                    
                    # Загрузка файла
                    price_file_upload = gr.File(
                        label="📄 Выберите файл прайс-листа (.txt)",
                        file_types=[".txt"]
                    )
                    
                    file_status = gr.Textbox(
                        label="Статус файла",
                        lines=2,
                        interactive=False,
                        placeholder="Файл не загружен"
                    )
                    
                    gr.Markdown("### 🔑 Настройки API")
                    
                    # API ключ
                    api_key_input = gr.Textbox(
                        label="🔐 API ключ Gemini",
                        placeholder="Введите ваш API ключ Gemini",
                        type="password"
                    )
                    
                    # Кнопки тестирования и обработки
                    with gr.Row():
                        test_connection_btn = gr.Button("🧪 Тестировать соединение", variant="secondary")
                        process_btn = gr.Button("🔄 Обработать прайс-лист", variant="primary")
                    
                    api_status = gr.Textbox(
                        label="Статус API",
                        lines=2,
                        interactive=False,
                        placeholder="API не тестировался"
                    )
                    
                    # Кнопка обновления каталога
                    update_catalog_btn = gr.Button("📚 Обновить каталог в БД OSTEC", variant="primary", size="lg")
                    
                    catalog_status = gr.Textbox(
                        label="Статус каталога OSTEC",
                        lines=3,
                        interactive=False,
                        placeholder="Каталог OSTEC не обновлялся"
                    )
                
                # Правая колонка - Результаты и экспорт
                with gr.Column(scale=1):
                    gr.Markdown("### 📊 Результаты обработки")
                    
                    processing_result = gr.Textbox(
                        label="Результат обработки",
                        lines=10,
                        interactive=False,
                        placeholder="Обработка не запущена...",
                        show_copy_button=True
                    )
                    
                    gr.Markdown("### 📤 Экспорт результатов")
                    gr.Markdown("*Экспорт обработанного каталога в различных форматах*")
                    
                    # Формат экспорта
                    export_format = gr.Radio(
                        choices=[
                            ("📊 Excel - полные данные", "xlsx"),
                            ("📄 TXT - текстовый отчет", "txt"),
                            ("📋 CSV - для импорта", "csv")
                        ],
                        label="Формат экспорта",
                        value="xlsx"
                    )
                    
                    # Кнопка экспорта
                    export_btn = gr.Button("📤 Экспортировать результаты", variant="primary")
                    
                    export_status = gr.Textbox(
                        label="Статус экспорта",
                        lines=2,
                        interactive=False,
                        placeholder="Выберите формат и нажмите 'Экспортировать'"
                    )
                    
                    # Файл для скачивания
                    export_file = gr.File(
                        label="📁 Скачать экспортированный файл",
                        visible=True,
                        interactive=False
                    )
            
            # Настройка обработчиков событий
            self._setup_handlers(
                price_file_upload, file_status, api_key_input, 
                test_connection_btn, process_btn, api_status,
                update_catalog_btn, catalog_status, processing_result,
                export_format, export_btn, export_file, export_status
            )
            
            return logout_btn
    
    def _setup_handlers(self, price_file_upload, file_status, api_key_input,
                       test_connection_btn, process_btn, api_status,
                       update_catalog_btn, catalog_status, processing_result,
                       export_format, export_btn, export_file, export_status):
        """Настройка обработчиков событий"""
        
        # Загрузка файла
        price_file_upload.change(
            fn=self.handle_file_upload,
            inputs=[price_file_upload],
            outputs=[file_status]
        )
        
        # Тестирование соединения
        test_connection_btn.click(
            fn=self.test_api_connection,
            inputs=[api_key_input],
            outputs=[api_status]
        )
        
        # Обработка прайс-листа
        process_btn.click(
            fn=self.process_price_list,
            inputs=[api_key_input],
            outputs=[processing_result, api_status]
        )
        
        # 🔧 ИСПРАВЛЕННОЕ обновление каталога - сохранение в БД OSTEC
        update_catalog_btn.click(
            fn=self.update_ostec_catalog_db,
            outputs=[catalog_status]
        )
        
        # Экспорт результатов
        export_btn.click(
            fn=self.export_results,
            inputs=[export_format],
            outputs=[export_file, export_status]
        )
    
    def handle_file_upload(self, uploaded_file):
        """Обработка загрузки файла"""
        if uploaded_file is None:
            self.current_file_path = None
            return "❌ Файл не выбран"
        
        try:
            # Копируем файл во временную директорию
            temp_dir = tempfile.gettempdir()
            self.current_file_path = os.path.join(temp_dir, "uploaded_price_list.txt")
            
            shutil.copy2(uploaded_file, self.current_file_path)
            
            # Проверяем содержимое файла
            with open(self.current_file_path, 'r', encoding='utf-16') as f:
                first_lines = [f.readline().strip() for _ in range(3)]
                first_lines = [line for line in first_lines if line]
            
            if not first_lines:
                return "❌ Файл пустой или имеет неверную кодировку"
            
            return f"✅ Файл загружен успешно\n📄 Имя: {os.path.basename(uploaded_file)}\n📋 Первая строка: {first_lines[0][:50]}..."
            
        except Exception as e:
            self.current_file_path = None
            return f"❌ Ошибка загрузки файла: {str(e)}"
    
    def test_api_connection(self, api_key):
        """Тестирование соединения с API Gemini"""
        if not api_key:
            return "❌ Введите API ключ"
        
        try:
            # Устанавливаем переменную окружения
            os.environ['GEMINI_API_KEY'] = api_key
            
            # Создаем тестовый экземпляр
            test_extractor = PriceExtractor()
            
            # Тестируем через внутренний процессор
            processor = test_extractor._GeminiTextProcessor(
                api_key_env_var='GEMINI_API_KEY',
                instructions="Тест соединения",
                model_name='gemini-2.0-flash-exp',
                generation_config={"temperature": 0.1}
            )
            
            return "✅ Соединение с API Gemini установлено успешно"
            
        except Exception as e:
            return f"❌ Ошибка соединения с API: {str(e)}"
    
    def process_price_list(self, api_key):
        """Обработка прайс-листа"""
        if not api_key:
            return "❌ Введите API ключ Gemini", "❌ API ключ не введен"
        
        if not self.current_file_path or not os.path.exists(self.current_file_path):
            return "❌ Сначала загрузите файл прайс-листа", "❌ Файл не загружен"
        
        try:
            # Устанавливаем переменную окружения
            os.environ['GEMINI_API_KEY'] = api_key
            
            # Создаем экземпляр price_extractor
            self.price_extractor = PriceExtractor()
            
            # Загружаем файл
            if not self.price_extractor.load_txt(self.current_file_path):
                return "❌ Ошибка загрузки файла в price_extractor", "❌ Ошибка загрузки"
            
            # Запускаем обработку асинхронно
            async def run_processing():
                return await self.price_extractor.process()
            
            # Выполняем обработку
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            success = loop.run_until_complete(run_processing())
            loop.close()
            
            if success:
                # Читаем результаты
                if os.path.exists(self.price_extractor.config.PROCESSING_OUTPUT_FILE):
                    with open(self.price_extractor.config.PROCESSING_OUTPUT_FILE, 'r', encoding='utf-8') as f:
                        self.processing_results = json.load(f)
                    
                    result_summary = f"✅ Обработка завершена успешно!\n\n"
                    result_summary += f"📊 Обработано позиций: {len(self.processing_results)}\n"
                    result_summary += f"📈 Статистика:\n"
                    result_summary += f"  • Успешных пачек: {self.price_extractor.successful_batches}\n"
                    result_summary += f"  • API запросов: {self.price_extractor.total_api_requests}\n\n"
                    
                    # Показываем примеры
                    result_summary += f"📋 Примеры обработанных позиций:\n"
                    for i, item in enumerate(self.processing_results[:3]):
                        if isinstance(item, dict):
                            name = item.get('наименование товара', 'Неизвестно')
                            article = item.get('артикул товара', 'Нет артикула')
                            result_summary += f"  {i+1}. {name}\n     Артикул: {article}\n"
                    
                    if len(self.processing_results) > 3:
                        result_summary += f"  ... и еще {len(self.processing_results) - 3} позиций\n"
                    
                    result_summary += f"\n💾 Данные готовы для обновления каталога OSTEC и экспорта"
                    
                    return result_summary, "✅ Обработка завершена"
                else:
                    return "⚠️ Обработка завершена, но файл результатов не найден", "⚠️ Файл не найден"
            else:
                return "❌ Обработка завершилась с ошибками. Проверьте логи.", "❌ Ошибка обработки"
                
        except Exception as e:
            return f"❌ Критическая ошибка обработки: {str(e)}", f"❌ Ошибка: {str(e)}"
    
    def update_ostec_catalog_db(self):
        """🔧 ИСПРАВЛЕННОЕ обновление каталога OSTEC в БД"""
        if not self.price_extractor:
            return "❌ Сначала обработайте прайс-лист"
        
        if not self.processing_results:
            return "❌ Нет результатов обработки для сохранения"
        
        try:
            # 🔧 СОХРАНЯЕМ В БД OSTEC (НЕ В БД КОНКУРЕНТОВ!)
            session_id = ostec_db.save_processed_items(
                self.processing_results, 
                source_type="price_list"
            )
            
            if session_id:
                return f"✅ Каталог OSTEC успешно обновлен!\n\n📊 Сохранено позиций: {len(self.processing_results)}\n💾 База данных: ostec_catalog.db\n📁 Сессия: {session_id}\n🕒 Время обновления: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            else:
                return "❌ Ошибка обновления каталога OSTEC в БД"
                
        except Exception as e:
            return f"❌ Критическая ошибка обновления БД OSTEC: {str(e)}"
    
    def export_results(self, export_format):
        """Экспорт результатов в выбранном формате"""
        if not self.price_extractor:
            return None, "❌ Сначала обработайте прайс-лист"
        
        if not self.processing_results:
            return None, "❌ Нет результатов для экспорта"
        
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            
            if export_format == "xlsx":
                # Экспорт в Excel
                filename = f"ostec_price_catalog_{timestamp}.xlsx"
                temp_file = os.path.join(tempfile.gettempdir(), filename)
                
                success = self.price_extractor.export_xlsx(temp_file)
                
                if success and os.path.exists(temp_file):
                    return temp_file, f"✅ Excel файл готов к скачиванию: {filename}"
                else:
                    return None, "❌ Ошибка создания Excel файла"
            
            elif export_format == "txt":
                # Экспорт в TXT
                filename = f"ostec_price_catalog_{timestamp}.txt"
                temp_file = os.path.join(tempfile.gettempdir(), filename)
                
                # Создаем текстовый отчет
                with open(temp_file, 'w', encoding='utf-8') as f:
                    f.write("=== ОТЧЕТ ПО ОБРАБОТАННОМУ ПРАЙС-ЛИСТУ OSTEC ===\n\n")
                    f.write(f"Дата создания: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write(f"Всего позиций: {len(self.processing_results)}\n\n")
                    f.write("--- КАТАЛОГ ТОВАРОВ OSTEC ---\n\n")
                    
                    for i, item in enumerate(self.processing_results, 1):
                        if isinstance(item, dict):
                            f.write(f"Позиция {i}:\n")
                            f.write(f"  Наименование: {item.get('наименование товара', 'Не указано')}\n")
                            f.write(f"  Артикул: {item.get('артикул товара', 'Не указан')}\n")
                            f.write(f"  Тип изделия: {item.get('тип изделия', 'Не указан')}\n")
                            f.write(f"  ГОСТ: {item.get('ГОСТ', 'Не указан')}\n")
                            f.write(f"  Покрытие: {item.get('тип покрытия/материал', 'Не указано')}\n")
                            f.write("\n")
                    
                    f.write("=== КОНЕЦ ОТЧЕТА ===\n")
                
                return temp_file, f"✅ TXT отчет готов к скачиванию: {filename}"
            
            elif export_format == "csv":
                # Экспорт в CSV
                filename = f"ostec_price_catalog_{timestamp}.csv"
                temp_file = os.path.join(tempfile.gettempdir(), filename)
                
                # Создаем CSV файл
                df = pd.DataFrame(self.processing_results)
                df.to_csv(temp_file, index=False, encoding='utf-8')
                
                return temp_file, f"✅ CSV файл готов к скачиванию: {filename}"
            
            else:
                return None, "❌ Неизвестный формат экспорта"
                
        except Exception as e:
            return None, f"❌ Ошибка экспорта: {str(e)}"


class ResultsInterface:
    """Класс для интерфейса результатов OSTEC с интегрированным mapper - РАБОТАЕТ С КОНКУРЕНТАМИ"""
    
    def __init__(self):
        # Инициализируем mapper если доступен
        if MAPPER_AVAILABLE:
            try:
                self.mapper = Mapper()
                self.mapper_status = "✅ Mapper загружен успешно"
                print("🚀 Mapper успешно инициализирован!")
            except Exception as e:
                self.mapper = None
                self.mapper_status = f"❌ Ошибка загрузки mapper: {e}"
                print(f"❌ Ошибка инициализации mapper: {e}")
        else:
            self.mapper = None
            self.mapper_status = "❌ Mapper недоступен - проверьте структуру файлов"
        
        # Хранилище для данных из первой вкладки
        self.shared_processed_data = None
    
    def create_interface(self, shared_data_state=None):
        """Создание интерфейса результатов с поддержкой общих данных"""
        with gr.Column():
            gr.Markdown("## 📊 Обработка Результатов (Mapper)")
            
            # Кнопка выхода из системы
            logout_btn = gr.Button("🚪 Выйти из системы", variant="stop", size="md")
            
            gr.Markdown("#### Анализ и маппинг продукции OSTEC")

            with gr.Tabs():
                with gr.Tab("🔧 Продвинутый маппинг (AI Mapper)"):
                    gr.Markdown("##### 🤖 AI-powered маппинг с реальным анализом данных")
                    
                    with gr.Row():
                        with gr.Column():
                            gr.Markdown("##### 🎯 Настройки AI Mapper")
                            
                            # API ключ для mapper
                            mapper_api_key = gr.Textbox(
                                label="🔑 API ключ Gemini для AI Mapper",
                                type="password",
                                placeholder="Введите Gemini API ключ для работы AI Mapper"
                            )
                            
                            # Кнопка тестирования API
                            test_mapper_api_btn = gr.Button("🧪 Тест API", variant="secondary")
                            
                            mapper_api_status = gr.Textbox(
                                label="Статус API",
                                lines=3,
                                interactive=False,
                                value=self.mapper_status
                            )
                            
                            # Настройки обработки
                            gr.Markdown("##### ⚙️ Настройки обработки")
                            
                            processing_timeout = gr.Slider(
                                minimum=30,
                                maximum=300,
                                value=120,
                                step=30,
                                label="Таймаут обработки (сек)",
                                info="Максимальное время ожидания результата"
                            )
                            
                            batch_size = gr.Slider(
                                minimum=1,
                                maximum=50,
                                value=10,
                                step=1,
                                label="Размер пакета",
                                info="Количество позиций для одновременной обработки"
                            )
                            
                            # Кнопка запуска AI mapper
                            advanced_mapping_btn = gr.Button("🚀 Запустить AI Mapper", variant="primary", size="lg")
                        
                        with gr.Column():
                            gr.Markdown("##### 📊 Статус и результаты")
                            
                            # Статус данных из первой вкладки
                            data_status = gr.Textbox(
                                label="Статус данных конкурентов",
                                lines=4,
                                interactive=False,
                                value="❌ Данные конкурентов не загружены. Обработайте PDF файл во вкладке 'Обработка файлов'"
                            )
                            
                            # Кнопка обновления статуса данных
                            refresh_data_btn = gr.Button("🔄 Обновить статус данных", variant="secondary")
                            
                            # Прогресс обработки
                            processing_progress = gr.Textbox(
                                label="Прогресс обработки",
                                lines=3,
                                interactive=False,
                                placeholder="Здесь будет отображен прогресс обработки..."
                            )
                            
                            # Результаты AI mapper
                            advanced_results = gr.Textbox(
                                label="Результаты AI Mapper",
                                lines=12,
                                interactive=True,
                                placeholder="Здесь будут отображены результаты работы AI Mapper...",
                                show_copy_button=True
                            )
                            
                            # Секция экспорта
                            gr.Markdown("##### 📤 Экспорт результатов")
                            
                            with gr.Row():
                                export_excel_btn = gr.Button("📊 Скачать Excel", variant="secondary", scale=1)
                                export_txt_btn = gr.Button("📄 Скачать TXT", variant="secondary", scale=1)
                                export_csv_btn = gr.Button("📋 Скачать CSV", variant="secondary", scale=1)
                            
                            export_status = gr.Textbox(
                                label="Статус экспорта",
                                lines=2,
                                interactive=True,
                                placeholder="Нажмите на любую кнопку экспорта..."
                            )
                            
                            export_file = gr.File(
                                label="📁 Скачать файл результатов",
                                visible=True,
                                interactive=False
                            )    
                            
                # 🔧 НОВАЯ ВКЛАДКА СРАВНЕНИЯ
                with gr.Tab("🔍 Сравнение с конкурентами"):
                    gr.Markdown("##### ⚖️ Сравнение продукции OSTEC с конкурентами")
                    
                    
                    
                    with gr.Row():
                        # Левая колонка - данные конкурентов (ПЕРЕМЕСТИЛИ СЮДА)
                        with gr.Column():
                            gr.Markdown("### 🔍 Продукция конкурентов")
                            
                            competitors_stats = gr.Textbox(
                                label="Статистика конкурентов",
                                lines=10,
                                interactive=False,
                                placeholder="Нажмите 'Обновить данные конкурентов'"
                            )
                            
                            refresh_competitors_btn = gr.Button("🔄 Обновить данные конкурентов", variant="secondary")
                        
                        # Правая колонка - данные OSTEC (ПЕРЕМЕСТИЛИ СЮДА)
                        with gr.Column():
                            gr.Markdown("### 🏢 Продукция OSTEC")
                            
                            ostec_stats = gr.Textbox(
                                label="Статистика OSTEC",
                                lines=10,
                                interactive=False,
                                placeholder="Нажмите 'Обновить данные OSTEC'"
                            )
                            
                            refresh_ostec_btn = gr.Button("🔄 Обновить данные OSTEC", variant="secondary")
                    # Секция сравнения
                    gr.Markdown("### ⚖️ Результаты сравнения")
                    
                    compare_btn = gr.Button("🔍 Сравнить продукцию", variant="primary", size="lg")
                    
                    comparison_results = gr.Textbox(
                        label="Результаты сравнения",
                        lines=15,
                        interactive=True,
                        show_copy_button=True,
                        placeholder="Нажмите 'Сравнить продукцию' для анализа..."
                    )
                    
                    # Экспорт результатов сравнения
                    export_comparison_btn = gr.Button("📊 Экспорт сравнения Excel", variant="secondary")
                    comparison_export_file = gr.File(label="📁 Скачать сравнение", visible=True)
                
                # Вкладка статистики
                with gr.Tab("📈 Статистика"):
                    gr.Markdown("##### 📊 Подробная статистика маппинга и анализа")
                    
                    with gr.Row():
                        with gr.Column():
                            gr.Markdown("##### 📊 Общие показатели")
                            
                            stats_refresh_btn = gr.Button("🔄 Обновить статистику", variant="primary")
                            
                            stats_display = gr.Textbox(
                                label="Общая статистика",
                                lines=15,
                                interactive=False,
                                placeholder="Нажмите 'Обновить статистику' для загрузки данных...",
                                show_copy_button=True
                            )
                        
                        with gr.Column():
                            gr.Markdown("##### 📈 Аналитика по категориям")
                            
                            # Кнопка экспорта статистики
                            export_stats_btn = gr.Button("📤 Экспорт статистики", variant="secondary")
                            
                            detailed_stats = gr.Textbox(
                                label="Детальная статистика по категориям",
                                lines=15,
                                interactive=False,
                                placeholder="Загрузите статистику для просмотра категорий...",
                                show_copy_button=True
                            )

            
            # Настройка обработчиков
            self._setup_handlers(
                test_mapper_api_btn, refresh_data_btn, advanced_mapping_btn,
                stats_refresh_btn, mapper_api_key, mapper_api_status,
                data_status, processing_progress, advanced_results, 
                stats_display, detailed_stats, shared_data_state,
                processing_timeout, batch_size, export_excel_btn, export_txt_btn, 
                export_csv_btn, export_file, export_status, export_stats_btn,
                refresh_ostec_btn, refresh_competitors_btn, ostec_stats, 
                competitors_stats, compare_btn, comparison_results,
                export_comparison_btn, comparison_export_file
            )
            
            return logout_btn
    
    def _setup_handlers(self, test_mapper_api_btn, refresh_data_btn, advanced_mapping_btn,
                   stats_refresh_btn, mapper_api_key, mapper_api_status,
                   data_status, processing_progress, advanced_results, 
                   stats_display, detailed_stats, shared_data_state,
                   processing_timeout, batch_size, export_excel_btn, export_txt_btn, 
                   export_csv_btn, export_file, export_status, export_stats_btn,
                   refresh_ostec_btn, refresh_competitors_btn, ostec_stats, 
                   competitors_stats, compare_btn, comparison_results,
                   export_comparison_btn, comparison_export_file):
        """Настройка обработчиков событий"""
        
        # Тестирование API маппера
        test_mapper_api_btn.click(
            fn=self.test_mapper_api,
            inputs=[mapper_api_key],
            outputs=[mapper_api_status]
        )
        
        # 🔧 ИСПРАВЛЕННОЕ обновление статуса данных - из БД конкурентов
        refresh_data_btn.click(
            fn=self.get_competitors_data_status,
            outputs=[data_status]
        )
        
        # Запуск AI маппера с настройками
        advanced_mapping_btn.click(
            fn=self.run_real_ai_mapper_with_competitors,
            inputs=[mapper_api_key, processing_timeout, batch_size],
            outputs=[processing_progress, advanced_results, data_status]
        )
        
        # Экспорт результатов конкурентов
        export_excel_btn.click(
            fn=self.export_competitors_to_excel,
            outputs=[export_file, export_status]
        )

        export_txt_btn.click(
            fn=self.export_competitors_to_txt,
            outputs=[export_file, export_status]
        )

        export_csv_btn.click(
            fn=self.export_competitors_to_csv,
            outputs=[export_file, export_status]
        )

        # Обработчики статистики
        stats_refresh_btn.click(
            fn=self.refresh_statistics,
            outputs=[stats_display, detailed_stats]
        )

        export_stats_btn.click(
            fn=self.export_statistics,
            outputs=[export_file, export_status]
        )
        
       
        refresh_competitors_btn.click(
            fn=self.get_competitors_stats,
            outputs=[competitors_stats]
        )

        refresh_ostec_btn.click(
            fn=self.get_ostec_stats,
            outputs=[ostec_stats]
        )
        
        compare_btn.click(
            fn=self.compare_ostec_with_competitors,
            outputs=[comparison_results]
        )
        
        export_comparison_btn.click(
            fn=self.export_comparison_to_excel,
            outputs=[comparison_export_file, export_status]
        )
    
    def test_mapper_api(self, api_key):
        """Тестирование API для AI маппера"""
        if not api_key:
            return "❌ Введите API ключ Gemini для маппера"
        
        if not MAPPER_AVAILABLE:
            return "❌ Mapper недоступен - проверьте структуру файлов mapper/"
        
        try:
            # Тестируем через GeminiDecoder
            decoder = GeminiDecoder()
            success, message = decoder.test_connection(api_key)
            
            if success:
                return f"✅ API ключ работает\n{self.mapper_status}\n🔗 Готов к работе с реальными данными"
            else:
                return f"❌ {message}"
        except Exception as e:
            return f"❌ Ошибка тестирования API: {str(e)}"
    
    def get_competitors_data_status(self):
        """🔧 ИСПРАВЛЕННОЕ получение статуса данных конкурентов из БД"""
        print(f"🔍 Загрузка данных конкурентов из БД...")
        
        try:
            # 🗄️ ЗАГРУЖАЕМ ИЗ БД КОНКУРЕНТОВ
            items, session_id = competitors_db.get_latest_processed_items()
            
            if items and len(items) > 0:
                print(f"✅ НАЙДЕНЫ ДАННЫЕ КОНКУРЕНТОВ В БД: {len(items)} позиций (сессия: {session_id})")
                
                # Сохраняем в собственное хранилище для быстрого доступа
                self.shared_processed_data = items
                
                # Показываем пример
                sample = items[0]
                name = sample.get('name', 'Неизвестно') if isinstance(sample, dict) else str(sample)[:30]
                company = sample.get('company_name', 'Неизвестно') if isinstance(sample, dict) else 'Неизвестно'
                
                return f"✅ Загружено конкурентов из БД: {len(items)} позиций\n📄 Сессия: {session_id}\n🏢 Компания: {company}\n📋 Пример: {name}\n🔄 Статус: ГОТОВО К ОБРАБОТКЕ\n💾 База данных: competitors_catalog.db"
            else:
                print("❌ Данные конкурентов не найдены в БД")
                return f"❌ Данные конкурентов не найдены в БД\n\n🔧 РЕШЕНИЕ:\n1. Обработайте PDF конкурента во вкладке '🤖 Обработка файлов'\n2. Убедитесь что получили список изделий\n3. Данные автоматически сохранятся в competitors_catalog.db\n4. Нажмите 'Обновить статус данных'\n\n📊 Статус БД конкурентов:\n{competitors_db.get_database_status()}"
                
        except Exception as e:
            print(f"❌ Ошибка загрузки конкурентов из БД: {e}")
            return f"❌ Ошибка загрузки конкурентов из БД: {e}\n\n🔧 Проверьте что файл competitors_catalog.db создан и доступен"
    
    
    
    def run_real_ai_mapper_with_competitors(self, mapper_api_key, timeout, batch_size):
        """🔧 ИСПРАВЛЕННЫЙ запуск AI маппера с данными конкурентов"""
        print(f"🚀 Запуск AI Mapper с данными конкурентов: timeout={timeout}с, batch={batch_size}")
        
        import os
        print(f"🔑 API КЛЮЧ УСТАНОВЛЕН: {mapper_api_key[:10]}...{mapper_api_key[-5:]}")
        os.environ['GEMINI_API_KEY'] = mapper_api_key
        print(f"🔑 ПЕРЕМЕННАЯ ОКРУЖЕНИЯ: {os.environ.get('GEMINI_API_KEY', 'НЕТ КЛЮЧА')[:10] if os.environ.get('GEMINI_API_KEY') else 'НЕТ КЛЮЧА'}")
        
        from mapper.mapper import Mapper
        mapper_instance = Mapper()        
                
        if not mapper_api_key:
            return "❌ API ключ не введен", "❌ Введите API ключ Gemini для маппера", "❌ API ключ не введен"
        
        if not MAPPER_AVAILABLE:
            return "❌ Mapper недоступен", "❌ Mapper недоступен - проверьте структуру файлов mapper/", "❌ Mapper недоступен"
        
        if not self.mapper:
            return "❌ Mapper не инициализирован", "❌ Mapper не инициализирован", "❌ Mapper не инициализирован"
        
        # 🗄️ ЗАГРУЖАЕМ ДАННЫЕ КОНКУРЕНТОВ ИЗ БД
        try:
            items, session_id = competitors_db.get_latest_processed_items()
            
            if not items or len(items) == 0:
                print("❌ Нет данных конкурентов в БД")
                return ("❌ Нет данных конкурентов в БД",
                        "❌ Данные конкурентов не найдены в competitors_catalog.db\n\n🔧 ПРОВЕРЬТЕ:\n1. PDF конкурента обработан во вкладке 'Обработка файлов'?\n2. Получен список изделий конкурента?\n3. Данные сохранены в БД конкурентов?\n\n💡 Попробуйте обработать PDF конкурента заново.",
                        "❌ Данные конкурентов отсутствуют в БД")
            
            print(f"✅ Загружено конкурентов из БД: {len(items)} позиций (сессия: {session_id})")
            
        except Exception as e:
            print(f"❌ Ошибка загрузки конкурентов из БД: {e}")
            return ("❌ Ошибка БД конкурентов", f"❌ Ошибка загрузки конкурентов из БД: {e}", "❌ Ошибка БД конкурентов")
        
        # 🔥 ЗАПУСК РЕАЛЬНОГО AI МАППЕРА
        try:
            print("🤖 Создание экземпляра маппера...")
            
            # Импортируем и создаем маппер
            from mapper.mapper import Mapper
            mapper_instance = Mapper()
            
            # Устанавливаем API ключ в переменную окружения
            import os
            os.environ['GEMINI_API_KEY'] = mapper_api_key
            
            print("📝 Преобразование данных конкурентов в формат маппера...")
            
            # Преобразуем данные конкурентов в формат для маппера
            dirty_positions = []
            for i, item in enumerate(items):
                # position = {
                #     "наименование товара": item.get('name', f'Позиция {i+1}'),
                #     "код": item.get('code', ''),
                #     "количество": item.get('quantity', 1),
                #     "ед_изм": item.get('unit', 'шт'),
                #     "компания": item.get('company_name', 'Конкурент')
                # }
                
                position = self._normalize_item_keys(item)
                dirty_positions.append(position)
                print(f"  {i+1}. {position['наименование товара']} | {position['код']}")
                
            print(f"🚀 Запуск обработки {len(dirty_positions)} позиций через маппер...")
            
            # Запускаем реальный маппер асинхронно
            import asyncio
            
            async def run_mapper():
                return await mapper_instance.process_request(dirty_positions)
            
            # Выполняем асинхронную функцию
            text_report, json_results = asyncio.run(run_mapper())
            
            print(f"✅ Маппер завершил работу успешно!")
            print(f"📊 Получено результатов: {len(json_results) if json_results else 0}")
            
            # Формируем итоговый отчет
            final_result = f"🔥 AI MAPPER - РЕАЛЬНЫЕ РЕЗУЛЬТАТЫ ОБРАБОТКИ\n\n"
            final_result += f"📊 ОБРАБОТАНО ПОЗИЦИЙ КОНКУРЕНТОВ: {len(items)}\n"
            final_result += f"📁 Сессия БД: {session_id}\n"
            final_result += f"⚙️ Настройки: таймаут {timeout}с, batch {batch_size}\n"
            final_result += f"🤖 Использован реальный AI маппер OSTEC\n"
            final_result += f"💾 База данных: competitors_catalog.db\n\n"
            
            # Добавляем результаты маппинга
            final_result += "🎯 РЕЗУЛЬТАТЫ МАППИНГА:\n"
            final_result += "=" * 50 + "\n"
            final_result += text_report
            final_result += "\n" + "=" * 50 + "\n"
            
            # Статистика
            successful_matches = 0
            if json_results:
                for result in json_results:
                    if (result and isinstance(result, dict) and 
                        result.get('processing_result') and 
                        result['processing_result'].get('артикул товара') != 'N/A'):
                        successful_matches += 1
            
            final_result += f"\n📈 СТАТИСТИКА:\n"
            final_result += f"✅ Успешных совпадений: {successful_matches}\n"
            final_result += f"❌ Без совпадений: {len(items) - successful_matches}\n"
            final_result += f"🎯 Процент успеха: {(successful_matches/len(items)*100):.1f}%\n"
            
            progress_msg = f"✅ AI MAPPER ЗАВЕРШЕН!\n📊 Обработано: {len(items)} позиций\n🎯 Найдено совпадений: {successful_matches}\n⏱️ Время: {timeout}с"
            data_status_msg = f"✅ Маппинг завершен: {successful_matches}/{len(items)} совпадений"
            
            # 💾 СОХРАНЯЕМ РЕЗУЛЬТАТЫ AI MAPPER ДЛЯ ОТОБРАЖЕНИЯ В СРАВНЕНИИ
            self.last_mapping_results = json_results
            print(f"💾 Результаты AI Mapper сохранены для отображения: {len(json_results) if json_results else 0} позиций")
            
            return progress_msg, final_result, data_status_msg
            
        except ImportError as e:
            error_msg = f"❌ Ошибка импорта маппера: {str(e)}\n💡 Проверьте структуру папки mapper/"
            print(f"❌ Ошибка импорта: {e}")
            return error_msg, error_msg, "❌ Ошибка импорта маппера"
            
        except Exception as e:
            error_msg = f"❌ Критическая ошибка маппера: {str(e)}"
            print(f"❌ Критическая ошибка маппера: {e}")
            import traceback
            traceback.print_exc()
            return error_msg, f"{error_msg}\n\n🔧 Проверьте:\n1. API ключ Gemini корректен?\n2. Файлы маппера на месте?\n3. Логи в консоли для деталей", "❌ Критическая ошибка маппера"
            
    
    
    def get_ostec_stats(self):
        """Получение статистики OSTEC"""
        try:
            items, session_id = ostec_db.get_latest_processed_items()
            
            if not items:
                return "❌ Нет данных OSTEC в БД\n\n🔧 ЗАГРУЗИТЕ КАТАЛОГ OSTEC:\n• 👑 Система управления → 📊 Обработка прайс-листов\n• 👑 Система управления → ⚙️ Настройки системы (Excel)\n• 💾 Данные сохранятся в ostec_catalog.db"
            
            stats = f"🏢 ЧТО НАШЕЛ МАППЕР В КАТАЛОГЕ OSTEC\n\n"
            stats += f"📊 Всего позиций OSTEC: {len(items)}\n"
            stats += f"📁 Сессия: {session_id}\n"
            stats += f"💾 Источник: Каталог OSTEC\n"
            stats += f"🗄️ База данных: ostec_catalog.db\n\n"
            
            # Анализ каталога OSTEC
            categories = {}
            total_quantity = 0
            
            for item in items:
                if isinstance(item, dict):
                    name = item.get('name', item.get('наименование товара', ''))
                    category = name.split()[0] if name else 'Неизвестно'
                    categories[category] = categories.get(category, 0) + 1
                    total_quantity += item.get('quantity', item.get('количество', 1))
            
            stats += f"📦 Общее количество в каталоге: {total_quantity}\n"
            stats += f"📂 Категорий OSTEC: {len(categories)}\n\n"
            
            stats += f"📋 ТОП-5 КАТЕГОРИЙ OSTEC:\n"
            sorted_cats = sorted(categories.items(), key=lambda x: x[1], reverse=True)
            for i, (cat, count) in enumerate(sorted_cats[:5], 1):
                stats += f"  {i}. {cat}: {count} поз.\n"
            
            stats += f"\n🎯 Каталог OSTEC готов для сопоставления с конкурентами!"
            
            return stats
            
        except Exception as e:
            return f"❌ Ошибка получения статистики OSTEC: {str(e)}"
    
    
    
    def get_competitors_stats(self):
        """Получение статистики конкурентов"""
        try:
            items, session_id = competitors_db.get_latest_processed_items()
            
            if not items:
                return "❌ Нет данных конкурентов в БД\n\n🔧 ЗАГРУЗИТЕ ДАННЫЕ КОНКУРЕНТОВ:\n• 🤖 Обработка файлов → загрузка PDF конкурентов\n• 📊 Получение списка изделий конкурентов\n• 💾 Автоматическое сохранение в competitors_catalog.db"
            
            stats = f"🔍 ЧТО БЫЛО У КОНКУРЕНТОВ (исходные данные)\n\n"
            stats += f"📊 Всего позиций: {len(items)}\n"
            stats += f"📁 Сессия: {session_id}\n"
            stats += f"💾 Источник: PDF файлы конкурентов\n"
            stats += f"🗄️ База данных: competitors_catalog.db\n\n"
            
            # Анализ данных конкурентов
            companies = {}
            categories = {}
            total_quantity = 0
            
            for item in items:
                if isinstance(item, dict):
                    company = item.get('company_name', 'Неизвестно')
                    companies[company] = companies.get(company, 0) + 1
                    
                    name = item.get('name', '')
                    category = name.split()[0] if name else 'Неизвестно'
                    categories[category] = categories.get(category, 0) + 1
                    
                    total_quantity += item.get('quantity', 1)
            
            stats += f"📦 Общее количество: {total_quantity}\n"
            stats += f"🏢 Компаний-конкурентов: {len(companies)}\n"
            stats += f"📂 Категорий продукции: {len(categories)}\n\n"
            
            stats += f"🏢 КОМПАНИИ-КОНКУРЕНТЫ:\n"
            for company, count in companies.items():
                stats += f"  • {company}: {count} поз.\n"
            
            stats += f"\n📋 ТОП-5 КАТЕГОРИЙ У КОНКУРЕНТОВ:\n"
            sorted_cats = sorted(categories.items(), key=lambda x: x[1], reverse=True)
            for i, (cat, count) in enumerate(sorted_cats[:5], 1):
                stats += f"  {i}. {cat}: {count} поз.\n"
            
            stats += f"\n🎯 Данные готовы для маппинга с каталогом OSTEC!"
            
            return stats
            
        except Exception as e:
            return f"❌ Ошибка получения статистики конкурентов: {str(e)}"
    
    
    
    def compare_ostec_with_competitors(self):
        """🔧 ИСПРАВЛЕННОЕ сравнение: показ РЕАЛЬНЫХ результатов AI маппинга"""
        try:
            # Получаем сырые данные конкурентов
            competitor_items, comp_session = competitors_db.get_latest_processed_items()
            if not competitor_items:
                return "❌ Нет данных конкурентов для сравнения\n\n🔧 Сначала обработайте PDF конкурента через 'Обработка файлов'"
            
            # Получаем данные OSTEC
            ostec_items, ostec_session = ostec_db.get_latest_processed_items()
            if not ostec_items:
                return "❌ Нет данных OSTEC для сравнения\n\n🔧 Сначала загрузите каталог OSTEC через 'Система управления'"
            
            print(f"🔍 Формируем сравнение на основе РЕАЛЬНЫХ результатов AI Mapper")
            
            # Проверяем есть ли результаты AI маппинга (сохраненные после запуска AI Mapper)
            mapping_results = getattr(self, 'last_mapping_results', None)
            
            # Формируем отчет
            report = f"🎯 РЕАЛЬНЫЕ РЕЗУЛЬТАТЫ AI MAPPER (КОНКУРЕНТ → OSTEC)\n\n"
            report += f"🔍 Исходных позиций конкурентов: {len(competitor_items)}\n"
            report += f"🏢 Позиций в каталоге OSTEC: {len(ostec_items)}\n"
            report += f"📁 Сессия конкурентов: {comp_session}\n"
            report += f"📁 Сессия OSTEC: {ostec_session}\n\n"
            
            if not mapping_results:
                report += "⚠️ НЕТ РЕЗУЛЬТАТОВ AI MAPPER!\n\n"
                report += "🔧 ЧТОБЫ УВИДЕТЬ РЕАЛЬНЫЕ РЕЗУЛЬТАТЫ МАППИНГА:\n"
                report += "1. Перейдите во вкладку '🔧 Продвинутый маппинг (AI Mapper)'\n"
                report += "2. Введите API ключ Gemini\n"
                report += "3. Нажмите '🚀 Запустить AI Mapper'\n"
                report += "4. Дождитесь завершения обработки\n"
                report += "5. Вернитесь сюда и нажмите '🔍 Сравнить продукцию' снова\n\n"
                report += "💡 AI Mapper использует машинное обучение для умного сопоставления!\n"
                return report
            
            report += "=" * 60 + "\n"
            report += "📊 РЕЗУЛЬТАТЫ ОБРАБОТКИ AI MAPPER\n"
            report += "=" * 60 + "\n\n"
            
            successful_mappings = 0
            failed_mappings = 0
            
            # Обрабатываем результаты AI маппинга
            for i, result in enumerate(mapping_results, 1):
                if not isinstance(result, dict):
                    continue
                
                # Извлекаем данные из результата AI маппера
                original_input = result.get('original_input', {})
                processing_result = result.get('processing_result', {})
                
                # Данные конкурента (исходные)
                comp_name = original_input.get('наименование товара', original_input.get('name', 'Неизвестно'))
                comp_code = original_input.get('код', original_input.get('code', 'Нет кода'))
                comp_company = original_input.get('компания', original_input.get('company_name', 'Конкурент'))
                comp_quantity = original_input.get('количество', original_input.get('quantity', 1))
                
                report += f"🔹 ПОЗИЦИЯ {i}\n"
                report += f"┌─ 🔍 КОНКУРЕНТ:\n"
                report += f"│   Компания: {comp_company}\n"
                report += f"│   Наименование: {comp_name}\n"
                report += f"│   Код конкурента: {comp_code}\n"
                report += f"│   Количество: {comp_quantity}\n"
                report += f"│\n"
                
                # Проверяем результат AI маппинга
                if (processing_result and 
                    isinstance(processing_result, dict) and 
                    processing_result.get('артикул товара') and 
                    processing_result.get('артикул товара') not in ['N/A', 'Неизвестно', 'нет данных']):
                    
                    # ✅ AI MAPPER НАШЕЛ СООТВЕТСТВИЕ
                    successful_mappings += 1
                    ostec_name = processing_result.get('наименование товара', 'Неизвестно')
                    ostec_code = processing_result.get('артикул товара', 'Нет кода')
                    
                    # Проверяем есть ли комплектация
                    kits = processing_result.get('комплектация', [])
                    
                    report += f"└─ ✅ НАЙДЕНО В OSTEC (AI MAPPER):\n"
                    report += f"    Наименование OSTEC: {ostec_name}\n"
                    report += f"    Артикул OSTEC: {ostec_code}\n"
                    report += f"    Статус: УСПЕШНОЕ AI СОПОСТАВЛЕНИЕ\n"
                    
                    # Показываем комплектацию если есть
                    if kits and len(kits) > 0:
                        report += f"    \n    📦 КОМПЛЕКТАЦИЯ:\n"
                        for kit in kits[:3]:  # Показываем первые 3 компонента
                            kit_code = kit.get('артикул_компонента', 'Нет кода')
                            kit_qty = kit.get('количество', 1)
                            kit_name = kit.get('наименование_компонента', 'Неизвестно')
                            report += f"      • {kit_code} (x{kit_qty}): {kit_name[:50]}{'...' if len(kit_name) > 50 else ''}\n"
                        
                        if len(kits) > 3:
                            report += f"      ... и еще {len(kits) - 3} компонентов\n"
                    
                else:
                    # ❌ AI MAPPER НЕ НАШЕЛ СООТВЕТСТВИЕ
                    failed_mappings += 1
                    
                    # Проверяем причину неудачи
                    if isinstance(processing_result, dict) and processing_result.get('error'):
                        reason = f"Ошибка AI: {processing_result.get('error', 'Неизвестная ошибка')}"
                    elif isinstance(processing_result, dict) and processing_result.get('message'):
                        reason = processing_result.get('message', 'Совпадений не найдено')
                    else:
                        reason = "AI Mapper не нашел подходящих аналогов"
                    
                    report += f"└─ ❌ НЕ НАЙДЕНО В OSTEC (AI MAPPER):\n"
                    report += f"    Причина: {reason}\n"
                    report += f"    Статус: ТРЕБУЕТ РУЧНОЙ ОБРАБОТКИ\n"
                
                report += f"\n" + "-" * 50 + "\n\n"
            
            # Итоговая статистика
            report += "=" * 60 + "\n"
            report += "📈 ИТОГОВАЯ СТАТИСТИКА AI MAPPER\n"
            report += "=" * 60 + "\n\n"
            
            total_processed = len(mapping_results)
            success_rate = (successful_mappings / total_processed * 100) if total_processed > 0 else 0
            
            report += f"✅ Успешных AI сопоставлений: {successful_mappings}\n"
            report += f"❌ Неудачных AI сопоставлений: {failed_mappings}\n"
            report += f"🎯 Процент успеха AI: {success_rate:.1f}%\n"
            report += f"🔍 Всего обработано AI: {total_processed} позиций\n"
            report += f"🤖 Использован: Реальный AI Mapper с Gemini\n\n"
            
            if success_rate >= 80:
                report += "🏆 ОТЛИЧНЫЙ РЕЗУЛЬТАТ AI! Большинство позиций успешно сопоставлено искусственным интеллектом.\n"
            elif success_rate >= 50:
                report += "✅ ХОРОШИЙ РЕЗУЛЬТАТ AI! AI Mapper показал удовлетворительные результаты.\n"
            elif success_rate >= 20:
                report += "⚠️ СРЕДНИЙ РЕЗУЛЬТАТ AI! AI Mapper частично справился с задачей.\n"
            else:
                report += "❌ НИЗКИЙ РЕЗУЛЬТАТ AI! Возможно, нужно улучшить качество данных или настройки AI.\n"
            
            report += f"\n💡 Это РЕАЛЬНЫЕ результаты работы AI Mapper!\n"
            report += f"🔧 Для повторного запуска используйте вкладку 'Продвинутый маппинг'\n"
            report += f"📊 Данные основаны на машинном обучении и анализе Gemini AI\n"
            
            return report
            
        except Exception as e:
            return f"❌ Ошибка отображения результатов AI Mapper: {str(e)}"
    
    

    
    def export_comparison_to_excel(self):
        """Исправленный экспорт результатов AI Mapper в Excel"""
        try:
            # Получаем сырые данные конкурентов
            competitor_items, comp_session = competitors_db.get_latest_processed_items()
            if not competitor_items:
                return None, "❌ Нет данных конкурентов для экспорта"
            
            # Получаем результаты AI маппинга
            mapping_results = getattr(self, 'last_mapping_results', None)
            if not mapping_results:
                return None, "❌ Нет результатов AI Mapper для экспорта. Сначала запустите AI Mapper."
            
            filename = f"ai_mapper_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
            temp_file = os.path.join(tempfile.gettempdir(), filename)
            
            # Создаем данные для экспорта на основе РЕАЛЬНЫХ результатов AI Mapper
            comparison_data = []
            successful_mappings = 0
            
            for i, result in enumerate(mapping_results):
                if not isinstance(result, dict):
                    continue
                    
                # Извлекаем данные из результата AI маппера
                original_input = result.get('original_input', {})
                processing_result = result.get('processing_result', {})
                
                # Данные конкурента (исходные)
                comp_name = original_input.get('наименование товара', original_input.get('name', 'Неизвестно'))
                comp_code = original_input.get('код', original_input.get('code', 'Нет кода'))
                comp_company = original_input.get('компания', original_input.get('company_name', 'Конкурент'))
                comp_quantity = original_input.get('количество', original_input.get('quantity', 1))
                
                # Проверяем результат AI маппинга
                if (processing_result and 
                    isinstance(processing_result, dict) and 
                    processing_result.get('артикул товара') and 
                    processing_result.get('артикул товара') not in ['N/A', 'Неизвестно', 'нет данных']):
                    
                    # Успешное сопоставление
                    successful_mappings += 1
                    ostec_name = processing_result.get('наименование товара', 'Неизвестно')
                    ostec_code = processing_result.get('артикул товара', 'Нет кода')
                    status = 'УСПЕШНОЕ AI СОПОСТАВЛЕНИЕ'
                    
                    # Информация о комплектации
                    kits = processing_result.get('комплектация', [])
                    kit_info = ""
                    if kits and len(kits) > 0:
                        kit_details = []
                        for kit in kits[:2]:  # Первые 2 компонента
                            kit_code = kit.get('артикул_компонента', '')
                            kit_qty = kit.get('количество', 1)
                            kit_name = kit.get('наименование_компонента', '')[:30]
                            kit_details.append(f"{kit_code} (x{kit_qty})")
                        kit_info = "; ".join(kit_details)
                        if len(kits) > 2:
                            kit_info += f" + еще {len(kits) - 2} компонентов"
                    
                else:
                    # Неуспешное сопоставление
                    ostec_name = "Аналог не найден в каталоге OSTEC"
                    ostec_code = "Нет аналога"
                    status = 'ТРЕБУЕТ РУЧНОЙ ОБРАБОТКИ'
                    kit_info = ""
                    
                    # Причина неудачи
                    if isinstance(processing_result, dict) and processing_result.get('error'):
                        reason = processing_result.get('error', 'Неизвестная ошибка')
                    elif isinstance(processing_result, dict) and processing_result.get('message'):
                        reason = processing_result.get('message', 'Совпадений не найдено')
                    else:
                        reason = "AI Mapper не нашел подходящих аналогов"
                    kit_info = f"Причина: {reason}"
                
                comparison_data.append({
                    'Позиция': i + 1,
                    'Компания_конкурента': comp_company,
                    'Наименование_конкурента': comp_name,
                    'Артикул_конкурента': comp_code,
                    'Количество_конкурента': comp_quantity,
                    'Статус_маппинга': status,
                    'Наименование_OSTEC': ostec_name,
                    'Артикул_OSTEC': ostec_code,
                    'Детали_и_комплектация': kit_info
                })
            
            # Создаем Excel с несколькими листами
            with pd.ExcelWriter(temp_file, engine='openpyxl') as writer:
                # Основной лист с результатами AI Mapper
                comparison_df = pd.DataFrame(comparison_data)
                comparison_df.to_excel(writer, sheet_name='Результаты AI Mapper', index=False)
                
                # Лист со статистикой
                total_processed = len(mapping_results)
                failed_mappings = total_processed - successful_mappings
                success_rate = (successful_mappings / total_processed * 100) if total_processed > 0 else 0
                
                stats_data = [
                    ['Показатель', 'Значение'],
                    ['Исходных позиций конкурентов', len(competitor_items)],
                    ['Обработано AI Mapper', total_processed],
                    ['Успешных AI сопоставлений', successful_mappings],
                    ['Неудачных AI сопоставлений', failed_mappings],
                    ['Процент успеха AI (%)', f"{success_rate:.1f}%"],
                    ['Сессия конкурентов', comp_session],
                    ['Дата обработки', datetime.now().strftime('%Y-%m-%d %H:%M:%S')],
                    ['Использован AI Mapper', 'Да (Gemini)'],
                    ['Тип результатов', 'Реальные результаты машинного обучения']
                ]
                
                stats_df = pd.DataFrame(stats_data[1:], columns=stats_data[0])
                stats_df.to_excel(writer, sheet_name='Статистика AI', index=False)
                
                # Лист с успешными сопоставлениями
                successful_data = [row for row in comparison_data if 'УСПЕШНОЕ' in row['Статус_маппинга']]
                if successful_data:
                    successful_df = pd.DataFrame(successful_data)
                    successful_df.to_excel(writer, sheet_name='Найденные соответствия', index=False)
                
                # Лист с неуспешными сопоставлениями
                failed_data = [row for row in comparison_data if 'ТРЕБУЕТ' in row['Статус_маппинга']]
                if failed_data:
                    failed_df = pd.DataFrame(failed_data)
                    failed_df.to_excel(writer, sheet_name='Требуют доработки', index=False)
            
            status_message = f"Экспортированы результаты AI Mapper: {successful_mappings}/{total_processed} совпадений ({success_rate:.1f}% успеха)"
            
            return temp_file, status_message
            
        except Exception as e:
            return None, f"❌ Ошибка экспорта результатов AI Mapper: {str(e)}"
    
    

    
    def export_competitors_to_excel(self):
        """Исправленный экспорт данных конкурентов в Excel"""
        try:
            items, session_id = competitors_db.get_latest_processed_items()
            if not items:
                return None, "❌ Нет данных конкурентов для экспорта"
            
            # Получаем результаты AI Mapper
            mapping_results = getattr(self, 'last_mapping_results', None)
            
            filename = f"competitors_with_mapping_{session_id}.xlsx"
            temp_file = os.path.join(tempfile.gettempdir(), filename)
            
            # Создаем правильную структуру данных
            df_data = []
            
            for i, item in enumerate(items):
                if isinstance(item, dict):
                    # Базовые данные конкурента
                    row_data = {
                        'Позиция': i + 1,
                        'Компания': item.get('company_name', 'Конкурент'),
                        'Наименование': item.get('наименование товара', item.get('name', '')),
                        'Артикул конкурента': item.get('код', item.get('code', '')),
                        'Количество': item.get('количество', item.get('quantity', 1))
                    }
                    
                    # Добавляем результаты AI Mapper
                    if mapping_results and i < len(mapping_results):
                        mapping_result = mapping_results[i]
                        
                        if isinstance(mapping_result, dict):
                            processing_result = mapping_result.get('processing_result', {})
                            
                            if (processing_result and 
                                isinstance(processing_result, dict) and 
                                processing_result.get('артикул товара') and 
                                processing_result.get('артикул товара') not in ['N/A', 'Неизвестно']):
                                
                                # Найдено соответствие
                                row_data.update({
                                    'Статус маппинга': 'УСПЕШНОЕ AI СОПОСТАВЛЕНИЕ',
                                    'Найдено в OSTEC': processing_result.get('наименование товара', 'Неизвестно'),
                                    'Артикул OSTEC': processing_result.get('артикул товара', 'Нет кода')
                                })
                            else:
                                # Не найдено
                                row_data.update({
                                    'Статус маппинга': 'ТРЕБУЕТ РУЧНОЙ ОБРАБОТКИ',
                                    'Найдено в OSTEC': 'Аналог не найден в каталоге OSTEC',
                                    'Артикул OSTEC': 'Нет аналога'
                                })
                        else:
                            # AI Mapper не запускался
                            row_data.update({
                                'Статус маппинга': 'Не обработано',
                                'Найдено в OSTEC': 'AI Mapper не запускался',
                                'Артикул OSTEC': 'Нет данных'
                            })
                    else:
                        # Нет результатов маппинга
                        row_data.update({
                            'Статус маппинга': 'Не обработано',
                            'Найдено в OSTEC': 'AI Mapper не запускался', 
                            'Артикул OSTEC': 'Нет данных'
                        })
                    
                    df_data.append(row_data)
            
            # Создаем DataFrame и сохраняем
            df = pd.DataFrame(df_data)
            
            with pd.ExcelWriter(temp_file, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name='Результаты маппинга', index=False)
            
            success_message = f"✅ Excel готов: {len(items)} позиций"
            if mapping_results:
                successful_count = sum(1 for row in df_data if 'УСПЕШНОЕ' in row['Статус маппинга'])
                success_message += f"\n🤖 AI Mapper: {successful_count}/{len(items)} совпадений"
            
            return temp_file, success_message
            
        except Exception as e:
            return None, f"❌ Ошибка экспорта: {str(e)}"
    

    
    def export_competitors_to_txt(self):
        """Экспорт данных конкурентов в TXT с результатами AI Mapper"""
        try:
            items, session_id = competitors_db.get_latest_processed_items()
            if not items:
                return None, "❌ Нет данных конкурентов для экспорта"
            
            # Получаем результаты AI Mapper
            mapping_results = getattr(self, 'last_mapping_results', None)
            
            filename = f"competitors_report_{session_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            temp_file = os.path.join(tempfile.gettempdir(), filename)
            
            # Создаем текстовый отчет с результатами маппинга
            report = f"""=== ОТЧЕТ ПО ПРОДУКЦИИ КОНКУРЕНТОВ С РЕЗУЛЬТАТАМИ AI MAPPER ===

    Дата создания: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
    Сессия: {session_id}
    Всего позиций конкурентов: {len(items)}

    --- ДЕТАЛЬНЫЙ КАТАЛОГ С МАППИНГОМ ---

    """
            
            for i, item in enumerate(items):
                if isinstance(item, dict):
                    # Базовые данные конкурента
                    report += f"Позиция {i+1}:\n"
                    report += f"  Компания: {item.get('company_name', 'Конкурент')}\n"
                    report += f"  Наименование: {item.get('наименование товара', item.get('name', ''))}\n"
                    report += f"  Артикул конкурента: {item.get('код', item.get('code', 'Нет артикула'))}\n"
                    report += f"  Количество: {item.get('количество', item.get('quantity', 1))}\n"
                    
                    # Добавляем результаты AI Mapper
                    if mapping_results and i < len(mapping_results):
                        mapping_result = mapping_results[i]
                        
                        if isinstance(mapping_result, dict):
                            processing_result = mapping_result.get('processing_result', {})
                            
                            if (processing_result and 
                                isinstance(processing_result, dict) and 
                                processing_result.get('артикул товара') and 
                                processing_result.get('артикул товара') not in ['N/A', 'Неизвестно']):
                                
                                # Найдено соответствие
                                report += f"  Статус маппинга: УСПЕШНОЕ AI СОПОСТАВЛЕНИЕ\n"
                                report += f"  Найдено в OSTEC: {processing_result.get('наименование товара', 'Неизвестно')}\n"
                                report += f"  Артикул OSTEC: {processing_result.get('артикул товара', 'Нет кода')}\n"
                            else:
                                # Не найдено
                                report += f"  Статус маппинга: ТРЕБУЕТ РУЧНОЙ ОБРАБОТКИ\n"
                                report += f"  Найдено в OSTEC: Аналог не найден в каталоге OSTEC\n"
                                report += f"  Артикул OSTEC: Нет аналога\n"
                        else:
                            report += f"  Статус маппинга: Не обработано\n"
                            report += f"  Найдено в OSTEC: AI Mapper не запускался\n"
                            report += f"  Артикул OSTEC: Нет данных\n"
                    else:
                        report += f"  Статус маппинга: Не обработано\n"
                        report += f"  Найдено в OSTEC: AI Mapper не запускался\n"
                        report += f"  Артикул OSTEC: Нет данных\n"
                    
                    report += "\n"
            
            # Статистика
            if mapping_results:
                successful_count = 0
                for i, item in enumerate(items):
                    if mapping_results and i < len(mapping_results):
                        mapping_result = mapping_results[i]
                        if isinstance(mapping_result, dict):
                            processing_result = mapping_result.get('processing_result', {})
                            if (processing_result and processing_result.get('артикул товара') and 
                                processing_result.get('артикул товара') not in ['N/A', 'Неизвестно']):
                                successful_count += 1
                
                report += f"""--- СТАТИСТИКА AI MAPPER ---

    Успешных сопоставлений: {successful_count}
    Неуспешных сопоставлений: {len(items) - successful_count}
    Процент успеха: {(successful_count/len(items)*100):.1f}%
    """
            
            report += f"""

    === КОНЕЦ ОТЧЕТА ===
    Сгенерировано системой OSTEC-ARRAY v2.0
    База данных: competitors_catalog.db
    """
            
            with open(temp_file, 'w', encoding='utf-8') as f:
                f.write(report)
            
            success_message = f"✅ TXT отчет готов: {len(items)} позиций"
            if mapping_results:
                success_message += f" с результатами AI Mapper"
            
            return temp_file, success_message
            
        except Exception as e:
            return None, f"❌ Ошибка экспорта в TXT: {str(e)}"
    
    
    
    def export_competitors_to_csv(self):
        """Экспорт данных конкурентов в CSV с результатами AI Mapper"""
        try:
            items, session_id = competitors_db.get_latest_processed_items()
            if not items:
                return None, "❌ Нет данных конкурентов для экспорта"
            
            # Получаем результаты AI Mapper
            mapping_results = getattr(self, 'last_mapping_results', None)
            
            filename = f"competitors_data_{session_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            temp_file = os.path.join(tempfile.gettempdir(), filename)
            
            # Создаем данные для CSV (та же структура что и в Excel)
            df_data = []
            
            for i, item in enumerate(items):
                if isinstance(item, dict):
                    # Базовые данные конкурента
                    row_data = {
                        'Позиция': i + 1,
                        'Компания': item.get('company_name', 'Конкурент'),
                        'Наименование': item.get('наименование товара', item.get('name', '')),
                        'Артикул_конкурента': item.get('код', item.get('code', '')),
                        'Количество': item.get('количество', item.get('quantity', 1))
                    }
                    
                    # Добавляем результаты AI Mapper
                    if mapping_results and i < len(mapping_results):
                        mapping_result = mapping_results[i]
                        
                        if isinstance(mapping_result, dict):
                            processing_result = mapping_result.get('processing_result', {})
                            
                            if (processing_result and 
                                isinstance(processing_result, dict) and 
                                processing_result.get('артикул товара') and 
                                processing_result.get('артикул товара') not in ['N/A', 'Неизвестно']):
                                
                                # Найдено соответствие
                                row_data.update({
                                    'Статус_маппинга': 'УСПЕШНОЕ AI СОПОСТАВЛЕНИЕ',
                                    'Найдено_в_OSTEC': processing_result.get('наименование товара', 'Неизвестно'),
                                    'Артикул_OSTEC': processing_result.get('артикул товара', 'Нет кода')
                                })
                            else:
                                # Не найдено
                                row_data.update({
                                    'Статус_маппинга': 'ТРЕБУЕТ РУЧНОЙ ОБРАБОТКИ',
                                    'Найдено_в_OSTEC': 'Аналог не найден в каталоге OSTEC',
                                    'Артикул_OSTEC': 'Нет аналога'
                                })
                        else:
                            row_data.update({
                                'Статус_маппинга': 'Не обработано',
                                'Найдено_в_OSTEC': 'AI Mapper не запускался',
                                'Артикул_OSTEC': 'Нет данных'
                            })
                    else:
                        row_data.update({
                            'Статус_маппинга': 'Не обработано', 
                            'Найдено_в_OSTEC': 'AI Mapper не запускался',
                            'Артикул_OSTEC': 'Нет данных'
                        })
                    
                    df_data.append(row_data)
            
            # Создаем DataFrame и сохраняем в CSV
            df = pd.DataFrame(df_data)
            df.to_csv(temp_file, index=False, encoding='utf-8')
            
            success_message = f"✅ CSV готов: {len(items)} позиций"
            if mapping_results:
                successful_count = sum(1 for row in df_data if 'УСПЕШНОЕ' in row['Статус_маппинга'])
                success_message += f" ({successful_count} совпадений AI)"
            
            return temp_file, success_message
            
        except Exception as e:
            return None, f"❌ Ошибка экспорта в CSV: {str(e)}"
    
    def refresh_statistics(self):
        """Обновление общей статистики"""
        try:
            # Статистика по конкурентам
            comp_items, comp_session = competitors_db.get_latest_processed_items()
            ostec_items, ostec_session = ostec_db.get_latest_processed_items()
            
            general_stats = f"📊 ОБЩАЯ СТАТИСТИКА СИСТЕМЫ\n\n"
            general_stats += f"🏢 OSTEC:\n"
            general_stats += f"  • Позиций: {len(ostec_items) if ostec_items else 0}\n"
            general_stats += f"  • Сессия: {ostec_session if ostec_items else 'Нет данных'}\n"
            general_stats += f"  • БД: ostec_catalog.db\n\n"
            
            general_stats += f"🔍 КОНКУРЕНТЫ:\n"
            general_stats += f"  • Позиций: {len(comp_items) if comp_items else 0}\n"
            general_stats += f"  • Сессия: {comp_session if comp_items else 'Нет данных'}\n"
            general_stats += f"  • БД: competitors_catalog.db\n\n"
            
            general_stats += f"🕒 Обновлено: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            general_stats += f"🎯 Система: OSTEC-ARRAY v2.0"
            
            # Детальная статистика
            detailed_stats = f"📈 ДЕТАЛЬНАЯ АНАЛИТИКА\n\n"
            
            if comp_items:
                # Анализ категорий конкурентов
                comp_categories = {}
                for item in comp_items:
                    if isinstance(item, dict):
                        name = item.get('name', '')
                        category = name.split()[0] if name else 'Неизвестно'
                        comp_categories[category] = comp_categories.get(category, 0) + 1
                
                detailed_stats += f"🔍 КАТЕГОРИИ КОНКУРЕНТОВ:\n"
                sorted_comp_cats = sorted(comp_categories.items(), key=lambda x: x[1], reverse=True)
                for cat, count in sorted_comp_cats[:5]:
                    detailed_stats += f"  • {cat}: {count} поз.\n"
                detailed_stats += f"\n"
            
            if ostec_items:
                # Анализ категорий OSTEC
                ostec_categories = {}
                for item in ostec_items:
                    if isinstance(item, dict):
                        name = item.get('name', item.get('наименование товара', ''))
                        category = name.split()[0] if name else 'Неизвестно'
                        ostec_categories[category] = ostec_categories.get(category, 0) + 1
                
                detailed_stats += f"🏢 КАТЕГОРИИ OSTEC:\n"
                sorted_ostec_cats = sorted(ostec_categories.items(), key=lambda x: x[1], reverse=True)
                for cat, count in sorted_ostec_cats[:5]:
                    detailed_stats += f"  • {cat}: {count} поз.\n"
            
            return general_stats, detailed_stats
            
        except Exception as e:
            error_msg = f"❌ Ошибка обновления статистики: {str(e)}"
            return error_msg, error_msg
    
    def export_statistics(self):
        """Экспорт общей статистики"""
        try:
            filename = f"system_statistics_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
            temp_file = os.path.join(tempfile.gettempdir(), filename)
            
            # Получаем данные
            comp_items, comp_session = competitors_db.get_latest_processed_items()
            ostec_items, ostec_session = ostec_db.get_latest_processed_items()
            
            with pd.ExcelWriter(temp_file, engine='openpyxl') as writer:
                # Общая статистика
                general_data = [
                    ['Параметр', 'OSTEC', 'Конкуренты'],
                    ['Количество позиций', len(ostec_items) if ostec_items else 0, len(comp_items) if comp_items else 0],
                    ['Текущая сессия', ostec_session if ostec_items else 'Нет данных', comp_session if comp_items else 'Нет данных'],
                    ['База данных', 'ostec_catalog.db', 'competitors_catalog.db'],
                    ['Дата экспорта', datetime.now().strftime('%Y-%m-%d %H:%M:%S'), datetime.now().strftime('%Y-%m-%d %H:%M:%S')]
                ]
                
                general_df = pd.DataFrame(general_data[1:], columns=general_data[0])
                general_df.to_excel(writer, sheet_name='Общая статистика', index=False)
            
            return temp_file, f"✅ Статистика экспортирована: {filename}"
            
        except Exception as e:
            return None, f"❌ Ошибка экспорта статистики: {str(e)}"

    

    def _normalize_item_keys(self, item: dict) -> dict:
            """
            Принимает словарь, заменяет английские ключи на русские IN-PLACE.
            Возвращает тот же измененный словарь.
            """
            KEY_MAP = {
                'name': 'наименование товара',
                'code': 'код',
                'quantity': 'количество',
                'unit': 'ед_изм',
                'company_name': 'компания',
                'description': 'описание'
            }
            
            # Создаем копию, чтобы безопасно изменять ключи, не влияя на оригинальный список items
            item_copy = item.copy()

            for eng_key, rus_key in KEY_MAP.items():
                # Если в словаре есть английский ключ
                if eng_key in item_copy:
                    # Переносим значение под русский ключ и удаляем английский
                    item_copy[rus_key] = item_copy.pop(eng_key)
            
            return item_copy

class SystemManagementInterface:
    """Класс для интерфейса системы управления - РАБОТАЕТ С БД OSTEC"""
    
    def __init__(self):
        self.price_extractor_interface = PriceExtractorInterface()
    
    def create_interface(self):
        """Создание интерфейса системы управления"""
        with gr.Column():
            gr.Markdown("## 👑 Система управления OSTEC")
            gr.Markdown("*Административные функции и обработка прайс-листов OSTEC*")
            
            # Кнопка выхода из системы
            logout_btn = gr.Button("🚪 Выйти из системы", variant="stop", size="md")
            
            # Вкладки системы управления
            with gr.Tabs():
                with gr.Tab("📊 Обработка прайс-листов OSTEC"):
                    # Интегрируем интерфейс price_extractor (сохраняет в БД OSTEC)
                    price_logout_btn = self.price_extractor_interface.create_interface()
                
                with gr.Tab("⚙️ Настройки системы"):
                    self.create_system_settings_tab()
                
                with gr.Tab("📈 Аналитика"):
                    gr.Markdown("### 📊 Системная аналитика")
                    gr.Markdown("*Аналитика будет добавлена в следующих версиях*")
            
            return logout_btn

    def create_system_settings_tab(self):
        """Создание вкладки настроек системы - РАБОТАЕТ С БД OSTEC"""
        gr.Markdown("### ⚙️ Настройки системы")
        
        with gr.Row():
            # Левая колонка - Загрузка готового прайса OSTEC
            with gr.Column(scale=1):
                gr.Markdown("#### 📊 Загрузка готового прайс-листа OSTEC")
                gr.Markdown("*Загрузить готовый прайс-лист в формате Excel для замены каталога OSTEC в БД*")
                
                # Загрузка Excel файла
                excel_upload = gr.File(
                    label="📄 Выберите Excel файл готового прайса OSTEC",
                    file_types=[".xlsx", ".xls"]
                )
                
                excel_file_status = gr.Textbox(
                    label="Статус файла",
                    lines=3,
                    interactive=False,
                    placeholder="Excel файл не загружен"
                )
                
                # Опции загрузки
                replace_mode = gr.Radio(
                    choices=[
                        ("🔄 Заменить весь каталог OSTEC", "replace"),
                        ("➕ Добавить к существующему каталогу OSTEC", "append")
                    ],
                    label="Режим загрузки",
                    value="replace"
                )
                
                # Кнопка загрузки в БД OSTEC
                load_excel_btn = gr.Button("📚 Загрузить прайс в БД OSTEC", variant="primary", size="lg")
                
                load_status = gr.Textbox(
                    label="Статус загрузки в БД OSTEC",
                    lines=4,
                    interactive=False,
                    placeholder="Загрузка не выполнялась"
                )
            
            # Правая колонка - Статистика БД OSTEC
            with gr.Column(scale=1):
                gr.Markdown("#### 📊 Статистика базы данных OSTEC")
                
                # Кнопка обновления статистики
                refresh_db_stats_btn = gr.Button("🔄 Обновить статистику БД OSTEC", variant="secondary")
                
                db_stats_display = gr.Textbox(
                    label="Статистика БД OSTEC",
                    lines=10,
                    interactive=False,
                    placeholder="Нажмите 'Обновить статистику' для загрузки данных..."
                )
                
                

                # Кнопки управления БД OSTEC
                with gr.Row():
                    backup_db_btn = gr.Button("💾 Бэкап БД OSTEC", variant="secondary", scale=1)
                    clear_db_btn = gr.Button("🗑️ Очистить БД OSTEC", variant="stop", scale=1)
                
                
                db_management_status = gr.Textbox(
                    label="Статус операций с БД OSTEC",
                    lines=3,
                    interactive=False,
                    placeholder="Операции не выполнялись"
                )
                
                # Скрытые кнопки подтверждения удаления
                with gr.Row(visible=False) as clear_confirmation_row:
                    confirm_clear_btn = gr.Button("✅ ДА, удалить БД OSTEC", variant="stop", scale=2)
                    cancel_clear_btn = gr.Button("❌ НЕТ, отменить", variant="secondary", scale=2)
                
                
        

        self._setup_system_settings_handlers(
            excel_upload, excel_file_status, replace_mode, load_excel_btn, load_status,
            refresh_db_stats_btn, db_stats_display, backup_db_btn, clear_db_btn, 
            db_management_status, clear_confirmation_row, confirm_clear_btn, cancel_clear_btn
        )

    
    def _setup_system_settings_handlers(self, excel_upload, excel_file_status, replace_mode, 
                                    load_excel_btn, load_status, refresh_db_stats_btn, 
                                    db_stats_display, backup_db_btn, clear_db_btn, db_management_status,
                                    clear_confirmation_row, confirm_clear_btn, cancel_clear_btn):
        """Настройка обработчиков для настроек системы"""
        
        
        
        # Обработка загрузки Excel файла
        excel_upload.change(
            fn=self.handle_excel_upload,
            inputs=[excel_upload],
            outputs=[excel_file_status]
        )
        
        # Загрузка прайса в БД OSTEC
        load_excel_btn.click(
            fn=self.load_excel_to_ostec_db,
            inputs=[excel_upload, replace_mode],
            outputs=[load_status]
        )
        
        # Обновление статистики БД OSTEC
        refresh_db_stats_btn.click(
            fn=self.refresh_ostec_db_statistics,
            outputs=[db_stats_display]
        )
        
        # Бэкап БД OSTEC
        backup_db_btn.click(
            fn=self.backup_ostec_database,
            outputs=[db_management_status]
        )
        
        # Первое нажатие - показать подтверждение
        clear_db_btn.click(
            fn=self.show_clear_confirmation,
            outputs=[db_management_status, clear_confirmation_row]
        )
        
        # Подтверждение очистки
        confirm_clear_btn.click(
            fn=self.confirm_clear_ostec_database,
            outputs=[db_management_status, clear_confirmation_row]
        )
        
        # Отмена очистки
        cancel_clear_btn.click(
            fn=self.cancel_clear_ostec_database,
            outputs=[db_management_status, clear_confirmation_row]
        )

    def show_clear_confirmation(self):
        """Показать подтверждение очистки БД OSTEC"""
        try:
            # Получаем текущую статистику OSTEC
            items, session_id = ostec_db.get_latest_processed_items()
            items_count = len(items) if items else 0
            
            if items_count == 0:
                return "ℹ️ База данных OSTEC уже пуста", gr.update(visible=False)
            
            confirmation_message = f"⚠️ ВНИМАНИЕ! Вы действительно хотите удалить ВСЮ базу данных OSTEC?\n\n📊 К удалению: {items_count} позиций OSTEC\n📁 Сессия: {session_id}\n\n❗ ЭТО ДЕЙСТВИЕ НЕОБРАТИМО!"
            
            return confirmation_message, gr.update(visible=True)
            
        except Exception as e:
            return f"❌ Ошибка получения информации о БД OSTEC: {str(e)}", gr.update(visible=False)

    def confirm_clear_ostec_database(self):
        """Подтвердить очистку БД OSTEC"""
        try:
            # Получаем статистику перед очисткой
            items, _ = ostec_db.get_latest_processed_items()
            items_count = len(items) if items else 0
            
            # Очищаем БД OSTEC
            ostec_db.clear_all_data()
            
            return f"✅ База данных OSTEC очищена!\n🗑️ Удалено позиций OSTEC: {items_count}\n💾 База данных: ostec_catalog.db\n🕒 Время: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", gr.update(visible=False)
            
        except Exception as e:
            return f"❌ Ошибка очистки БД OSTEC: {str(e)}", gr.update(visible=False)

    def cancel_clear_ostec_database(self):
        """Отменить очистку БД OSTEC"""
        return "✅ Очистка БД OSTEC отменена", gr.update(visible=False)

    # Замените существующий метод clear_ostec_database на этот (для совместимости):
    def clear_ostec_database(self):
        """Устаревший метод - теперь используется confirm_clear_ostec_database"""
        return self.confirm_clear_ostec_database()[0]
        
        
    def handle_excel_upload(self, uploaded_file):
        """Обработка загрузки Excel файла"""
        if uploaded_file is None:
            return "❌ Excel файл не выбран"
        
        try:
            # Читаем Excel файл для анализа
            df = pd.read_excel(uploaded_file, engine='openpyxl')
            
            # Анализируем структуру файла
            total_rows = len(df)
            columns = list(df.columns)
            
            # Проверяем наличие ключевых колонок для OSTEC
            required_columns = ['наименование товара', 'артикул товара', 'тип изделия']
            missing_columns = [col for col in required_columns if col not in columns]
            
            if missing_columns:
                return f"⚠️ ВНИМАНИЕ: Отсутствуют обязательные колонки для каталога OSTEC:\n{', '.join(missing_columns)}\n\nФайл может быть обработан с ошибками."
            
            # Показываем превью данных
            preview_data = df.head(3).to_string(max_cols=5)
            
            return f"✅ Excel файл OSTEC загружен успешно!\n\n📊 Строк данных: {total_rows}\n📋 Колонок: {len(columns)}\n\n🔍 Превью данных:\n{preview_data[:200]}..."
            
        except Exception as e:
            return f"❌ Ошибка чтения Excel файла OSTEC: {str(e)}"

    

    def load_excel_to_ostec_db(self, uploaded_file, replace_mode):
        """🔧 ИСПРАВЛЕННАЯ загрузка Excel файла в БД OSTEC"""
        if uploaded_file is None:
            return "❌ Сначала загрузите Excel файл"
        
        try:
            # Читаем Excel файл
            df = pd.read_excel(uploaded_file, engine='openpyxl')
            
            if df.empty:
                return "❌ Excel файл пуст"
            
            # Преобразуем DataFrame в формат для БД OSTEC
            formatted_items = []
            
            for _, row in df.iterrows():
                item = {
                    'name': str(row.get('наименование товара', '')).strip(),
                    'description': str(row.get('тип изделия', '')).strip(),
                    'code': str(row.get('артикул товара', '')).strip(),
                    'quantity': int(row.get('количество', 1)) if pd.notna(row.get('количество')) else 1,
                    'price': float(row.get('цена', 0.0)) if pd.notna(row.get('цена')) else 0.0,
                    'category': str(row.get('категория', '')).strip(),
                    'gost': str(row.get('ГОСТ', '')).strip(),
                    'coating': str(row.get('тип покрытия/материал', '')).strip()
                }
                
                # Пропускаем пустые записи
                if item['name'] and item['name'] != 'nan':
                    formatted_items.append(item)
            
            if not formatted_items:
                return "❌ Не найдено валидных записей в Excel файле"
            
            # Получаем текущую статистику OSTEC
            old_items, old_session = ostec_db.get_latest_processed_items()
            old_count = len(old_items) if old_items else 0
            
            print(f"📊 Текущее состояние БД OSTEC: {old_count} позиций")
            print(f"📝 Режим загрузки: {replace_mode}")
            print(f"📥 К загрузке: {len(formatted_items)} позиций")
            
            # Обработка режимов загрузки в БД OSTEC
            if replace_mode == "replace":
                # РЕЖИМ ЗАМЕНЫ - полная очистка БД OSTEC и замена
                try:
                    print("🔄 Выполняется режим ЗАМЕНЫ каталога OSTEC...")
                    
                    # Очищаем БД OSTEC
                    ostec_db.clear_all_data()
                    
                    # Сохраняем новые данные OSTEC
                    session_id = ostec_db.save_processed_items(
                        formatted_items, 
                        source_type="excel_import"
                    )
                    
                    if session_id:
                        # Проверяем результат
                        new_items, _ = ostec_db.get_latest_processed_items()
                        final_count = len(new_items) if new_items else 0
                        
                        return f"✅ Каталог OSTEC полностью заменен!\n\n📊 Было позиций: {old_count}\n🗑️ Удалено из БД OSTEC: {old_count}\n➕ Загружено позиций: {len(formatted_items)}\n📊 Итого в БД OSTEC: {final_count}\n📁 Новая сессия: {session_id}\n💾 База данных: ostec_catalog.db\n🕒 Время: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
                    else:
                        return "❌ Ошибка сохранения новых данных в БД OSTEC"
                        
                except Exception as e:
                    print(f"❌ Критическая ошибка замены каталога OSTEC: {e}")
                    return f"❌ Ошибка замены каталога OSTEC: {str(e)}"
            
            elif replace_mode == "append":
                # РЕЖИМ ДОБАВЛЕНИЯ - добавление к существующему каталогу OSTEC с проверкой дубликатов
                try:
                    print("➕ Выполняется добавление к каталогу OSTEC с проверкой дубликатов...")
                    
                    # Получаем ВСЕ существующие данные OSTEC
                    existing_items, existing_session = ostec_db.get_latest_processed_items()
                    print(f"📊 Существующих позиций в БД OSTEC: {len(existing_items) if existing_items else 0}")
                    
                    if existing_items:
                        print("🔄 Проверяем дубликаты по артикулам и названиям...")
                        
                        # Создаем множества для быстрой проверки дубликатов
                        existing_codes = set()
                        existing_names = set()
                        existing_combinations = set()  # Комбинации артикул+название
                        
                        for item in existing_items:
                            if isinstance(item, dict):
                                # Пробуем разные варианты полей для артикула
                                code = str(item.get('code', item.get('артикул товара', ''))).strip()
                                # Пробуем разные варианты полей для названия
                                name = str(item.get('name', item.get('наименование товара', ''))).strip()
                                
                                print(f"🔍 Существующий: код='{code}', название='{name[:30]}...'")
                                
                                if code and code != 'nan':
                                    existing_codes.add(code.lower())
                                if name and name != 'nan':
                                    existing_names.add(name.lower())
                                if code and name and code != 'nan' and name != 'nan':
                                    existing_combinations.add(f"{code.lower()}|{name.lower()}")
                        
                        print(f"📊 В БД найдено: {len(existing_codes)} уникальных кодов, {len(existing_names)} уникальных названий")
                        
                        # Фильтруем новые позиции, исключая дубликаты
                        unique_new_items = []
                        duplicates_found = []
                        
                        for i, item in enumerate(formatted_items):
                            code = str(item.get('code', '')).strip()
                            name = str(item.get('name', '')).strip()
                            
                            print(f"🔍 Проверяем новый #{i+1}: код='{code}', название='{name[:30]}...'")
                            
                            is_duplicate = False
                            duplicate_reason = ""
                            
                            # Проверка по артикулу (если есть)
                            if code and code != 'nan' and code.lower() in existing_codes:
                                is_duplicate = True
                                duplicate_reason = f"дубликат по артикулу '{code}'"
                                print(f"❌ {duplicate_reason}")
                            
                            # Проверка по названию (если артикул не дубликат)
                            elif name and name != 'nan' and name.lower() in existing_names:
                                is_duplicate = True
                                duplicate_reason = f"дубликат по названию '{name[:50]}'"
                                print(f"❌ {duplicate_reason}")
                            
                            # Проверка по комбинации артикул+название
                            elif (code and name and code != 'nan' and name != 'nan' and 
                                f"{code.lower()}|{name.lower()}" in existing_combinations):
                                is_duplicate = True
                                duplicate_reason = f"дубликат по комбинации '{code}' + '{name[:30]}'"
                                print(f"❌ {duplicate_reason}")
                            
                            if is_duplicate:
                                duplicates_found.append({
                                    'code': code,
                                    'name': name,
                                    'reason': duplicate_reason
                                })
                                print(f"🔄 Исключен дубликат: {duplicate_reason}")
                            else:
                                unique_new_items.append(item)
                                print(f"✅ Уникальная позиция: {code} - {name[:30]}")
                                
                                # Добавляем в множества для проверки следующих позиций в этом же файле
                                if code and code != 'nan':
                                    existing_codes.add(code.lower())
                                if name and name != 'nan':
                                    existing_names.add(name.lower())
                                if code and name and code != 'nan' and name != 'nan':
                                    existing_combinations.add(f"{code.lower()}|{name.lower()}")
                        
                        duplicates_count = len(duplicates_found)
                        unique_count = len(unique_new_items)
                        
                        print(f"📊 Итог проверки: исключено дубликатов {duplicates_count}, к добавлению уникальных {unique_count}")
                        
                        if unique_count == 0:
                            # Формируем детальный отчет о дубликатах
                            duplicates_report = ""
                            if duplicates_count <= 5:
                                for i, dup in enumerate(duplicates_found, 1):
                                    duplicates_report += f"  {i}. {dup['code']} - {dup['name'][:40]}{'...' if len(dup['name']) > 40 else ''}\n"
                            else:
                                for i, dup in enumerate(duplicates_found[:3], 1):
                                    duplicates_report += f"  {i}. {dup['code']} - {dup['name'][:40]}{'...' if len(dup['name']) > 40 else ''}\n"
                                duplicates_report += f"  ... и еще {duplicates_count - 3} дубликатов\n"
                            
                            return f"ℹ️ Все позиции уже существуют в каталоге OSTEC!\n\n📊 Было позиций: {len(existing_items)}\n📥 Загружено из файла: {len(formatted_items)}\n🔄 Найдено дубликатов: {duplicates_count}\n➕ Добавлено уникальных: 0\n📊 Осталось позиций: {len(existing_items)}\n📈 Реальный прирост: +0\n\n🔍 НАЙДЕННЫЕ ДУБЛИКАТЫ:\n{duplicates_report}\n💡 Все товары из файла уже присутствуют в каталоге OSTEC!"
                        
                        # Объединяем существующие данные OSTEC с уникальными новыми
                        all_items = existing_items + unique_new_items
                        actually_added = len(unique_new_items)
                    else:
                        print("📝 Существующих данных OSTEC нет, создаем новый каталог...")
                        all_items = formatted_items
                        duplicates_count = 0
                        actually_added = len(formatted_items)
                        unique_new_items = formatted_items
                    
                    print(f"📊 Итого к сохранению в БД OSTEC: {len(all_items)} позиций")
                    
                    # Сохраняем ВСЕ данные (старые + уникальные новые) в БД OSTEC
                    session_id = ostec_db.save_processed_items(
                        all_items, 
                        source_type="excel_append"
                    )
                    
                    if session_id:
                        print(f"✅ Все данные OSTEC сохранены с сессией: {session_id}")
                        
                        # Проверяем итоговый результат
                        final_items, _ = ostec_db.get_latest_processed_items()
                        final_count = len(final_items) if final_items else 0
                        
                        result_msg = f"✅ Каталог OSTEC успешно дополнен!\n\n"
                        result_msg += f"📊 Было позиций: {old_count}\n"
                        result_msg += f"📥 Загружено из файла: {len(formatted_items)}\n"
                        
                        if existing_items and duplicates_count > 0:
                            result_msg += f"🔄 Исключено дубликатов: {duplicates_count}\n"
                        
                        result_msg += f"➕ Добавлено уникальных: {actually_added}\n"
                        result_msg += f"📊 Стало позиций: {final_count}\n"
                        result_msg += f"📈 Реальный прирост: +{actually_added}\n"
                        result_msg += f"📁 Объединенная сессия: {session_id}\n"
                        result_msg += f"💾 База данных: ostec_catalog.db\n"
                        result_msg += f"🕒 Время: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
                        
                        if existing_items and duplicates_count > 0:
                            # Показываем примеры дубликатов
                            duplicates_preview = ""
                            for i, dup in enumerate(duplicates_found[:2], 1):
                                duplicates_preview += f"  {i}. {dup['code']} - {dup['name'][:30]}{'...' if len(dup['name']) > 30 else ''}\n"
                            if duplicates_count > 2:
                                duplicates_preview += f"  ... и еще {duplicates_count - 2}\n"
                            
                            result_msg += f"🔍 ИСКЛЮЧЕННЫЕ ДУБЛИКАТЫ (примеры):\n{duplicates_preview}\n"
                            result_msg += f"✅ Дубликаты автоматически исключены! Все старые данные OSTEC сохранены!"
                        else:
                            result_msg += f"✅ Все старые данные OSTEC сохранены! Дубликатов не найдено."
                        
                        return result_msg
                    else:
                        return "❌ Ошибка сохранения объединенных данных OSTEC"
                        
                except Exception as e:
                    print(f"❌ Ошибка добавления к каталогу OSTEC: {e}")
                    import traceback
                    traceback.print_exc()
                    return f"❌ Ошибка добавления к каталогу OSTEC: {str(e)}"
            
            else:
                return "❌ Неизвестный режим загрузки"
                
        except Exception as e:
            print(f"❌ Общая критическая ошибка загрузки в БД OSTEC: {e}")
            return f"❌ Критическая ошибка загрузки в БД OSTEC: {str(e)}"
    
    def refresh_ostec_db_statistics(self):
        """🔧 ИСПРАВЛЕННОЕ обновление статистики БД OSTEC"""
        try:
            # Получаем статистику через ostec_db
            stats = ostec_db.get_database_status()
            
            # Получаем последние данные OSTEC
            items, session_id = ostec_db.get_latest_processed_items()
            
            stats_text = f"📊 СТАТИСТИКА БАЗЫ ДАННЫХ OSTEC\n\n"
            stats_text += f"📁 База данных: ostec_catalog.db\n"
            stats_text += f"🕒 Обновлено: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
            
            if items:
                stats_text += f"📈 ОСНОВНЫЕ ПОКАЗАТЕЛИ OSTEC:\n"
                stats_text += f"  • Всего позиций OSTEC: {len(items)}\n"
                stats_text += f"  • Последняя сессия: {session_id}\n"
                
                # Анализируем типы изделий OSTEC
                types_count = {}
                total_quantity = 0
                
                for item in items:
                    if isinstance(item, dict):
                        # Пробуем разные поля для названия
                        name = item.get('name', item.get('наименование товара', ''))
                        item_type = name.split()[0] if name else 'Неизвестно'
                        types_count[item_type] = types_count.get(item_type, 0) + 1
                        
                        # Пробуем разные поля для количества
                        quantity = item.get('quantity', item.get('количество', 1))
                        total_quantity += quantity
                
                stats_text += f"  • Общее количество: {total_quantity}\n"
                stats_text += f"  • Типов изделий OSTEC: {len(types_count)}\n\n"
                
                stats_text += f"📋 ТОП-5 ТИПОВ ИЗДЕЛИЙ OSTEC:\n"
                sorted_types = sorted(types_count.items(), key=lambda x: x[1], reverse=True)
                for i, (item_type, count) in enumerate(sorted_types[:5], 1):
                    stats_text += f"  {i}. {item_type}: {count} поз.\n"
                
                stats_text += f"\n💾 Данные OSTEC готовы для сравнения с конкурентами"
            else:
                stats_text += "❌ База данных OSTEC пуста\n"
                stats_text += "\n🔧 ЗАГРУЗИТЕ ДАННЫЕ OSTEC:\n"
                stats_text += "• Обработайте прайс-лист OSTEC\n"
                stats_text += "• Загрузите готовый Excel каталог OSTEC\n"
            
            return stats_text
            
        except Exception as e:
            return f"❌ Ошибка получения статистики БД OSTEC: {str(e)}"

    def backup_ostec_database(self):
        """🔧 ИСПРАВЛЕННОЕ создание бэкапа БД OSTEC"""
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_filename = f"ostec_catalog_backup_{timestamp}.db"
            backup_path = os.path.join(tempfile.gettempdir(), backup_filename)
            
            # Копируем файл БД OSTEC
            shutil.copy2("ostec_catalog.db", backup_path)
            
            return f"✅ Бэкап БД OSTEC создан успешно!\n📁 Файл: {backup_filename}\n📂 Путь: {backup_path}\n🕒 Время: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            
        except Exception as e:
            return f"❌ Ошибка создания бэкапа БД OSTEC: {str(e)}"

    def clear_ostec_database(self):
        """🔧 ИСПРАВЛЕННАЯ очистка БД OSTEC"""
        try:
            # Получаем статистику перед очисткой
            items, _ = ostec_db.get_latest_processed_items()
            items_count = len(items) if items else 0
            
            # Очищаем БД OSTEC
            ostec_db.clear_all_data()
            
            return f"✅ База данных OSTEC очищена!\n🗑️ Удалено позиций OSTEC: {items_count}\n💾 База данных: ostec_catalog.db\n🕒 Время: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            
        except Exception as e:
            return f"❌ Ошибка очистки БД OSTEC: {str(e)}"










