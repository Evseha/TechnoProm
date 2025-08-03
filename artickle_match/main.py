from initial_handler import InitialHandler

string = {"Наименование": "Металлорукав из оцинкованной стали, Двн =26,5 мм", 
          "тип_документа": "null", 
          "код": "TH407PR4Z", 
          "изготовитель": "Cosmec", 
          "ед_изм": "м", 
          "количество": "8"}

if __name__ == "__main__":
    handler = InitialHandler(item=string, 
                            matching_excel_file='2025_05_05&2023_07_19&Конкурентс_артикулами.xlsx',
                            excel_file_sheet_name='СВОД(объединенные ячейки)',
                            excel_file_column_name='Unnamed: 1')
    
    out = handler.read_excel_column()
    print(out, type(out))
    