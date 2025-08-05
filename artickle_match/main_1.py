from initial_handler import InitialHandler

if __name__ == "__main__":
    handler = InitialHandler(json_path='data.json', 
                             matching_excel_file='ostec_matching_table.xlsx',
                                excel_file_sheet_name='list',
                                excel_file_column_name='Артикул конкурента')
    
    print(handler.check_similarity())
    