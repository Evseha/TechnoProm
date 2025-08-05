import json
import pandas as pd


class InitialHandler:
    def __init__(self, json_path: str, matching_excel_file: str,
                 excel_file_sheet_name: str, excel_file_column_name: str):
        """
        Выполняет первичную обработку - из поступающей на вход строки описания считывает артикул
        изделия и выполняет поиск аналога этого изделия среди изделий OSTEC  

        Args:
            item (dict): запись позиции из файла заказа вида {"Наименование": "", "тип_документа": "", "код": "", "изготовитель": "", "ед_изм": "", "количество": ""}
            matching_excel_file (str): xlsx-файл с сопоставленными артикулами OSTEC и конкурентов 
            excel_file_sheet_name (str): название листа в xlsx-файле
            excel_file_column_name (str): название столбца с артикулами конкурентов в xlsx-файле 
            
        """
        self.json_path = json_path
        self.json_data = []  
        self.matching_excel_file = matching_excel_file
        self.excel_file_sheet_name = excel_file_sheet_name
        self.excel_file_column_name = excel_file_column_name
        
        self.df = None


    def read_json_file(self):
        try:
            with open(self.json_path, 'r', encoding='utf-8') as f:
                self.json_data = json.load(f)
                print(f"The file '{self.json_path}' has been read successfully")
        except FileNotFoundError:
            print(f"Error: The file '{self.json_path}' was not found.")
            exit()
        except json.JSONDecodeError:
            print(f"Error: Could not decode JSON from '{self.json_path}'. Check file format.")
            exit()


    def read_excel_file(self):
        try:
            # Load the Excel file into a pandas DataFrame
            self.df = pd.read_excel(self.matching_excel_file, sheet_name=self.excel_file_sheet_name)

            # Check if the column exists
            if self.excel_file_column_name not in self.df.columns:
                print(f"Error: Column '{self.excel_file_column_name}' not found in the sheet '{self.excel_file_sheet_name}'. Available columns: {list(self.df.columns)}")
            else:
                print(f"The file '{self.matching_excel_file}' has been read successfully")
        except FileNotFoundError:
            print(f"Error: The file '{self.matching_excel_file}' was not found.")
        except Exception as e:
            print(f"An error occurred: {e}")
       
 
    def check_similarity(self):
        self.read_json_file()
        self.read_excel_file()

        partnumbers = []
        for json_item in self.json_data:
            partnumbers.append(json_item['код'])
        
        # Get the rows where the values exist
        matching_rows_df = self.df[self.df['Артикул конкурента'].isin(partnumbers)]
        # Собираем остековские артикул и название для тех арт-в конкурентов которые нашлись в таблице
        matching_ostec_products = matching_rows_df[['Артикул OSTEC', 'Наименование OSTEC новое']].values.tolist()
        for i in matching_ostec_products:
            i.insert(0, 1)
        # Получаем артикулы конкурентов, которые присутствовали в таблице
        matching_competitors_partnumbers = matching_rows_df['Артикул конкурента'].values.tolist()
        # Получаем артикулы конкурентов, которые отсутствовали в таблице
        nonmatching_competitors_partnumbers = [value for value in partnumbers if value not in matching_competitors_partnumbers]
        # Собираем словари из json для тех арт-лов конкурентов которые не нашлись в таблице
        nonmatching_products = []
        for json_item in self.json_data:
            if json_item['код'] in nonmatching_competitors_partnumbers:
                nonmatching_products.append([0] + [json_item])
        
        output_list =  matching_ostec_products + nonmatching_products 
 
        output_filename = "input.txt"

        with open(output_filename, 'w', encoding='utf-8') as file:
            file.write(str(output_list))

        print(f"The results have been written to '{output_filename}' ")
