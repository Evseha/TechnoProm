

import __main__
import gradio as gr
from auth_system import AuthSystem
from system_management import (
    LoginInterface, 
    AdminAccessInterface, 
    FileProcessingInterface, 
    ResultsInterface, 
    SystemManagementInterface
)


class MainInterface:
    """Главный класс интерфейса приложения"""
    
    def __init__(self):
        # Инициализация всех компонентов системы
        self.auth_system = AuthSystem()
        self.login_interface = LoginInterface(self.auth_system)
        self.admin_access_interface = AdminAccessInterface(self.auth_system)
        self.file_processing = FileProcessingInterface()
        self.results_interface = ResultsInterface()
        self.system_management = SystemManagementInterface()
        
        # ОБЩЕЕ хранилище данных между вкладками
        self.shared_data = None
        print("🔧 MainInterface инициализирован")
    
    def create_interface(self):
        """Создание основного интерфейса"""
        with gr.Blocks(title="OSTEC-ARRAY System v2.0", theme=gr.themes.Soft()) as interface:
            gr.Markdown("# 🏢 OSTEC-ARRAY System v2.0")
            gr.Markdown("## 🚀 Система классификации спецификаций кабеленесущих систем на основе ИИ")
            
            # Состояния приложения
            app_state = gr.State("auth")  # "auth", "user_interface"
            user_data = gr.State(None)
            
            # ГЛОБАЛЬНОЕ состояние для данных между вкладками
            shared_data_state = gr.State(None)
            print("🔧 Состояния интерфейса созданы")
            
            # Контейнер для интерфейсов
            with gr.Column():
                # Начальный интерфейс - авторизация
                auth_tabs = gr.Tabs()
                with auth_tabs:
                    # Вкладка входа
                    with gr.Tab("🔐 Вход"):
                        user_state, login_success_state = self.login_interface.create_login_interface()
                    
                    # Вкладка административного доступа
                    with gr.Tab("🔑 Административный доступ"):
                        self.admin_access_interface.create_admin_access_interface()
                
                # Интерфейс для авторизованных пользователей (изначально скрыт)
                user_tabs = gr.Tabs(visible=False)
                with user_tabs:
                    # Вкладка обработки файлов (всегда видна для авторизованных)
                    with gr.Tab("🤖 Обработка файлов Конкурента "):
                        file_logout_btn, processed_data_state = self.file_processing.create_interface()
                        print("🔧 Вкладка обработки файлов создана")
                    
                    # Вкладка результатов (всегда видна для авторизованных)
                    with gr.Tab("📊 Обработка Результатов (Mapper)"):
                        # ПЕРЕДАЕМ shared_data_state в results_interface
                        results_logout_btn = self.results_interface.create_interface(shared_data_state)
                        print("🔧 Вкладка результатов создана")
                    
                    # Административная вкладка (видна только для админов)
                    admin_system_tab = gr.Tab("👑 Система управления OSTEC", visible=False)
                    with admin_system_tab:
                        # Пустая вкладка системы управления (НЕ та же что в админ-доступе)
                        system_logout_btn = self.system_management.create_interface()
            
            # Функция переключения на пользовательский интерфейс
            def switch_to_user_interface(user_data_input, login_success):
                """Переключение на пользовательский интерфейс после успешного входа"""
                if login_success and user_data_input:
                    user_role = user_data_input.get('role', 'user')
                    
                    if user_role == 'admin':
                        # Админ видит все 3 вкладки
                        return (
                            gr.update(visible=False),  # auth_tabs - скрыть
                            gr.update(visible=True),   # user_tabs - показать
                            gr.update(visible=True),   # admin_system_tab - показать для админа
                            "user_interface"           # app_state
                        )
                    else:
                        # Обычный пользователь видит только 2 вкладки
                        return (
                            gr.update(visible=False),  # auth_tabs - скрыть
                            gr.update(visible=True),   # user_tabs - показать
                            gr.update(visible=False),  # admin_system_tab - скрыть для user
                            "user_interface"           # app_state
                        )
                else:
                    # Неуспешный вход - остаемся на экране авторизации
                    return (
                        gr.update(visible=True),   # auth_tabs - показать
                        gr.update(visible=False),  # user_tabs - скрыть
                        gr.update(visible=False),  # admin_system_tab - скрыть
                        "auth"                     # app_state
                    )
            
            def switch_to_auth_interface():
                """Переключение на интерфейс авторизации"""
                # Очищаем данные при выходе
                self.shared_data = None
                print("🔄 Выход из системы - данные очищены")
                
                return (
                    gr.update(visible=True),   # auth_tabs - показать
                    gr.update(visible=False),  # user_tabs - скрыть
                    gr.update(visible=False),  # admin_system_tab - скрыть
                    "auth",                    # app_state
                    None,                      # user_data - сбросить
                    False,                     # login_success_state - сбросить
                    None                       # shared_data_state - сбросить
                )
            
            def sync_data_to_shared(processed_data):
                """ИСПРАВЛЕННАЯ синхронизация данных из FileProcessing в общее хранилище"""
                print(f"🔄 SYNC вызвана с данными: {type(processed_data)}")
                print(f"📊 Размер данных: {len(processed_data) if processed_data else 0}")
                
                if processed_data and len(processed_data) > 0:
                    # Сохраняем в общее хранилище
                    self.shared_data = processed_data
                    self.results_interface.shared_processed_data = processed_data
                    
                    print(f"✅ Данные сохранены в общее хранилище: {len(processed_data)} позиций")
                    if processed_data:
                        print(f"📋 Пример данных: {processed_data[0]}")
                    
                    return processed_data
                else:
                    print("❌ Данные пустые или None")
                    self.shared_data = None
                    self.results_interface.shared_processed_data = None
                    return None
            
            # Функция для принудительного получения данных из FileProcessing
            def force_get_data():
                """Принудительное получение данных из FileProcessing"""
                print("🔧 Принудительное получение данных...")
                
                # Проверяем есть ли данные в file_processing
                if hasattr(self.file_processing, 'processed_data') and self.file_processing.processed_data:
                    data = self.file_processing.processed_data
                    print(f"📊 Найдены данные в file_processing: {len(data) if data else 0}")
                    return data
                
                print("❌ Данные в file_processing не найдены")
                return None
            
            # Обработчик успешного входа
            login_success_state.change(
                fn=switch_to_user_interface,
                inputs=[user_state, login_success_state],
                outputs=[auth_tabs, user_tabs, admin_system_tab, app_state]
            )
            
            # ИСПРАВЛЕННАЯ синхронизация данных - с отладкой
            processed_data_state.change(
                fn=sync_data_to_shared,
                inputs=[processed_data_state],
                outputs=[shared_data_state]
            )
            
            # Обработчики выхода из системы
            file_logout_btn.click(
                fn=switch_to_auth_interface,
                outputs=[auth_tabs, user_tabs, admin_system_tab, app_state, user_data, login_success_state, shared_data_state]
            )
            
            results_logout_btn.click(
                fn=switch_to_auth_interface,
                outputs=[auth_tabs, user_tabs, admin_system_tab, app_state, user_data, login_success_state, shared_data_state]
            )
            
            system_logout_btn.click(
                fn=switch_to_auth_interface,
                outputs=[auth_tabs, user_tabs, admin_system_tab, app_state, user_data, login_success_state, shared_data_state]
            )
            
            print("🔧 Все обработчики настроены")
        
        return interface
    
    def launch(self, **kwargs):
        """Запуск интерфейса"""
        interface = self.create_interface()
        return interface.launch(**kwargs)


if __name__ == "__main__":
    # Создание и запуск главного интерфейса
    app = MainInterface()
    
    # 🔥 ДОБАВИТЬ ЭТУ СТРОКУ:
    __main__.app = app  # Делаем app доступным глобально
    
    # Запуск с настройками
    app.launch(
        server_name="0.0.0.0",  # Доступ с любого IP
        server_port=7860,       # Порт
        share=True,             # Создать публичную ссылку
        debug=True,             # Режим отладки
        show_error=True         # Показывать ошибки
    )


