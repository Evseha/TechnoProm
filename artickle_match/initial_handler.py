import pandas as pd


class InitialHandler:
    def __init__(self, item: dict, matching_excel_file: str,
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
        self.item = item
        self.matching_excel_file = matching_excel_file
        self.excel_file_sheet_name = excel_file_sheet_name
        self.excel_file_column_name = excel_file_column_name  
        self.df = None

    def read_excel_column(self):
        try:
            # Load the Excel file into a pandas DataFrame
            self.df = pd.read_excel(self.matching_excel_file, sheet_name=self.excel_file_sheet_name)

            # Check if the column exists
            if self.excel_file_column_name not in self.df.columns:
                print(f"Error: Column '{self.excel_file_column_name}' not found in the sheet '{self.excel_file_sheet_name}'. Available columns: {list(self.df.columns)}")
            else:
                response = self.df.loc[self.df[self.excel_file_column_name] == self.item["код"], ['Unnamed: 2', 'Unnamed: 3']]

                return response.to_string() if len(response) > 0 else self.item

        except FileNotFoundError:
            print(f"Error: The file '{self.matching_excel_file}' was not found.")
        except Exception as e:
            print(f"An error occurred: {e}")
       
 
    def check_similarity(self):
        pass
