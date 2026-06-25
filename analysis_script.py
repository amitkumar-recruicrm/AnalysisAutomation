import os
from dotenv import load_dotenv
import pandas as pd
import pyodbc
import mysql.connector
import psycopg2
from openpyxl.styles import Font,Alignment
from openpyxl import Workbook
from bullhorn_centralized_data import createbullhorncentralizeddata
from jobadder_centralized_data import createjobaddercentralizeddata
from cats_centralized_data import createcatscentralizeddata
from loxo_centralised_data import createloxocentralizeddata
import tkinter as tk
from tkinter import ttk,messagebox,PhotoImage
from getpass import getpass
import ctypes
import sys
import io
import time

# Load environment variables from .env file
load_dotenv()


def main(database_platform, database, schema, export_filename, system, filter1 , filter2, filter3= '1=1', filter4= '1=1', filter5= '1=1', filter6= '1=1'):

    if system == 'BullHorn':
        createbullhorncentralizeddata(database, filter1, filter2, filter3)
    elif system == 'JobAdder':
        createjobaddercentralizeddata(database, filter1, filter2, filter3, filter4, filter5, filter6)
    elif system == 'CATS':
        createcatscentralizeddata(database, filter1, filter2, filter3, filter4, filter5, filter6)
    elif system == 'Loxo':
        createloxocentralizeddata(database, filter1, filter2, filter3, filter4, filter5, filter6)
    try:
        for entity in ['candidate','company','contact','job','note']:   # ,'deal'
        # for entity in ['candidate','contact','job','assignment','note']:   # ,'deal'
        # for entity in ['note']: 
            rows, columns= generate_sql_query(database_platform, database, entity, schema)

            data = [list(row) for row in rows]
            df = pd.DataFrame(data, columns=columns)

            if not os.path.exists('Analysis Documents'):
                os.makedirs('Analysis Documents')

            file_path = 'Analysis Documents/' + export_filename + '.xlsx'
                
            if os.path.exists(file_path):
                # Load existing workbook
                writer = pd.ExcelWriter(file_path, engine='openpyxl', mode='a', if_sheet_exists='replace')
            else:
                # Create new workbook if file does not exist
                writer = pd.ExcelWriter(file_path, engine='openpyxl')

            with writer:
                df.to_excel(writer, index=False, sheet_name = entity)
                workbook = writer.book
                worksheet = writer.sheets[entity]

                for column in worksheet.columns:
                    header = str(column[0].value or '')
                    max_line_len = 0
                    for cell in column:
                        val = str(cell.value or '')
                        lines = val.split('\n')
                        for line in lines:
                            if len(line) > max_line_len:
                                max_line_len = len(line)
                    adjusted_width = max_line_len + 4
                    if "remark" in header.lower():
                        adjusted_width = max(adjusted_width, 45)
                    else:
                        adjusted_width = max(adjusted_width, 15)
                    adjusted_width = min(adjusted_width, 80)

                    worksheet.column_dimensions[column[0].column_letter].width = adjusted_width
                    for cell in column:
                        cell.alignment = Alignment(wrap_text=True)

    except (pyodbc.Error, mysql.connector.Error) as e:
        print("Database error:", e)
    except Exception as e:
        print("Analysis Script - Error:", e)

def prompt_for_credentials():
    sql_server_uid = input("Enter SQL Server User ID: ")
    sql_server_pwd = getpass("Enter SQL Server Password: ")
    mysql_user = input("Enter MySQL User ID: ")
    mysql_pwd = getpass("Enter MySQL Password: ")
    postgres_user = input("Enter Postgres User ID: ")
    postgres_pwd = getpass("Enter Postgres Password: ")

    # Write credentials to .env file
    with open('.env', 'w') as f:
        f.write(f'SQL_SERVER_UID={sql_server_uid}\n')
        f.write(f'SQL_SERVER_PWD={sql_server_pwd}\n')
        f.write(f'MYSQL_USER={mysql_user}\n')
        f.write(f'MYSQL_PWD={mysql_pwd}\n')
        f.write(f'POSTGRES_USER={postgres_user}\n')
        f.write(f'POSTGRES_PWD={postgres_pwd}\n')


# Check if .env file exists
if not os.path.exists('.env'):
    print("Database credentials not found. Please provide the following information:")
    prompt_for_credentials()

# Now load environment variables from .env again to get the updated values
load_dotenv()

def establish_connection(platform,database=''):
    if platform == 'SqlServer':
        return pyodbc.connect(f'DRIVER={{/usr/local/lib/libmsodbcsql.17.dylib}};SERVER=localhost;DATABASE={database};UID={os.getenv('SQL_SERVER_UID')};PWD={os.getenv('SQL_SERVER_PWD')}')
    elif platform == 'PostgreSQL':  
        return psycopg2.connect(dbname=database, user=os.getenv('POSTGRES_USER'), password=os.getenv('POSTGRES_PWD'), host='localhost', port='5432')
    elif platform == 'MySql':
        return mysql.connector.connect(host='localhost', database=database, user=os.getenv('MYSQL_USER'), password=os.getenv('MYSQL_PWD'))
    else:
        raise ValueError(f'Unsupported database platform: {platform}')

def execute_count_query(catalog, table, col, platform, schema, conn):
    count_result=0
    if platform == 'SqlServer':
        cursor = conn.cursor()
        count_query = f"""
            SELECT COUNT(*) FROM {catalog}centralized.dbo.{table}
            where NULLIF(NULLIF(CAST("{col}" AS NVARCHAR(MAX)), '0.00'), '0') != ''
        """
        with conn.cursor() as cursor:
            cursor.execute(count_query)
            count_result = cursor.fetchone()[0]

    elif platform == 'MySql':
        cursor = conn.cursor()
        count_query = f"""
            SELECT COUNT(*) FROM {catalog}centralized.{table}
            where NULLIF(NULLIF(`{col}`, '0.00'), '0') != ''
        """
        with conn.cursor() as cursor:
            cursor.execute(count_query)
            count_result = cursor.fetchone()[0]
    
    elif platform == 'PostgreSQL':
        cursor = conn.cursor()
        count_query = f"""
            SELECT COUNT(*) FROM public.temp_table_postgresql
            where NULLIF(NULLIF(CAST("{col}" AS TEXT), '0.00'), '0') != ''
        """
        with conn.cursor() as cursor:
            cursor.execute(count_query)
            count_result = cursor.fetchone()[0]
    
    else:
        raise ValueError(f'Unsupported database platform: {platform}')

    return count_result > 0

def meta_data_check(catalog, schema, type, col, conn):
    count_result=0
    if type=='candidate':
        cursor = conn.cursor()
        count_query = f"""
                SELECT count(*) from {catalog}centralized.{schema}{'.' if schema!='' else ''}metaCandidate
                where fieldname='{col}'
        """
        with conn.cursor() as cursor:
            cursor.execute(count_query)
            count_result = cursor.fetchone()[0]
        
    elif type=='company':
        cursor = conn.cursor()
        count_query = f"""
                SELECT count(*) from {catalog}centralized.{schema}{'.' if schema!='' else ''}metaCompany
                where fieldname='{col}'
        """
        with conn.cursor() as cursor:
            cursor.execute(count_query)
            count_result = cursor.fetchone()[0]
    
    elif type=='contact':
        cursor = conn.cursor()
        count_query = f"""
                SELECT count(*) from {catalog}centralized.{schema}{'.' if schema!='' else ''}metaContact
                where fieldname='{col}'
        """
        with conn.cursor() as cursor:
            cursor.execute(count_query)
            count_result = cursor.fetchone()[0]

    elif type=='job':
        cursor = conn.cursor()
        count_query = f"""
                SELECT count(*) from {catalog}centralized.{schema}{'.' if schema!='' else ''}metaJob
                where fieldname='{col}'
        """
        with conn.cursor() as cursor:
            cursor.execute(count_query)
            count_result = cursor.fetchone()[0]

    elif type=='assignment':
        cursor = conn.cursor()
        count_query = f"""
                SELECT count(*) from {catalog}centralized.{schema}{'.' if schema!='' else ''}metaAssignment
                where fieldname='{col}'
        """
        with conn.cursor() as cursor:
            cursor.execute(count_query)
            count_result = cursor.fetchone()[0]

    elif type=='deal':
        cursor = conn.cursor()
        count_query = f"""
                SELECT count(*) from {catalog}centralized.{schema}{'.' if schema!='' else ''}metaDeal
                where fieldname='{col}'
        """
        with conn.cursor() as cursor:
            cursor.execute(count_query)
            count_result = cursor.fetchone()[0]

    elif type=='note':
        cursor = conn.cursor()
        count_query = f"""
                SELECT count(*) from {catalog}centralized.{schema}{'.' if schema!='' else ''}metaNote
                where fieldname='{col}'
        """
        with conn.cursor() as cursor:
            cursor.execute(count_query)
            count_result = cursor.fetchone()[0]
    return count_result > 0
    
    
def meta_displayname_check(catalog, type, schema, col, conn):
    displayName = ''  # Default value
    
    if type == 'candidate':
        table = f"{catalog}centralized.{schema}{'.' if schema!='' else ''}displayCandidateNames"
    elif type == 'company':
        table = f"{catalog}centralized.{schema}{'.' if schema!='' else ''}displayCompanyNames"
    elif type == 'contact':
        table = f"{catalog}centralized.{schema}{'.' if schema!='' else ''}displayContactNames"
    elif type == 'job':
        table = f"{catalog}centralized.{schema}{'.' if schema!='' else ''}displayJobNames"
    else:
        return displayName  
    
    query = f"""
        SELECT display FROM {table} WHERE columnName='{col}'
    """

    with conn.cursor() as cursor:
        cursor.execute(query)
        result = cursor.fetchone()  # Fetch one row

    # Check if result is not None before accessing [0]
    if result:
        displayName = result[0]

    return displayName
    

def fetch_column_names(platform, catalog, table):
    conn = establish_connection(platform,catalog+'centralized')
    if platform == 'SqlServer':
        cursor = conn.cursor()
        try:
            cursor.execute(f"""
                SELECT string_agg(column_name, ',')
                FROM information_schema.columns 
                WHERE Table_catalog='{catalog}centralized' AND TABLE_SCHEMA='dbo' AND TABLE_NAME='{table}'
            """)
            column_names = cursor.fetchone()[0]
        finally:
            cursor.close()
    elif platform == 'MySql':
        cursor = conn.cursor()
        try:
            cursor.execute(f"""SET SESSION group_concat_max_len = 1000000""")
            cursor.execute(f"""
                SELECT GROUP_CONCAT(column_name SEPARATOR ',') 
                FROM information_schema.columns 
                WHERE TABLE_SCHEMA='{catalog}centralized' AND TABLE_NAME='{table}'
            """)
            column_names = cursor.fetchone()[0]
        finally:
            cursor.close()
    elif platform == 'PostgreSQL':
        cursor = conn.cursor()
        try:
            cursor.execute(f"""
                SELECT string_agg(column_name, ',') 
                FROM information_schema.columns 
                WHERE table_catalog = '{catalog}' AND table_schema = 'public' AND table_name = 'temp_table_postgresql'
            """)
            column_names = cursor.fetchone()[0]
        finally:
            cursor.close()
    else:
        raise ValueError(f'Unsupported database platform: {platform}')
    return column_names

def get_table_columns(cursor, table, platform, catalog, schema):
    if platform == 'MySql':
        query = f"SELECT column_name FROM information_schema.columns WHERE TABLE_SCHEMA='{catalog}' AND TABLE_NAME='{table}'"
        cursor.execute(query)
        columns = [row[0] for row in cursor.fetchall()]
    elif platform == 'PostgreSQL':
        cursor.execute(f"""
                SELECT COLUMN_NAME
                FROM information_schema.columns 
                WHERE table_catalog = %s AND table_schema = %s AND table_name = %s
            """, (catalog, schema, table))
        columns = [row[0] for row in cursor.fetchall()]
    elif platform == 'SqlServer':
        query = f"SELECT column_name FROM information_schema.columns where Table_catalog='{catalog}' AND TABLE_SCHEMA='{schema}' AND TABLE_NAME='{table}'"
        cursor.execute(query)
        columns = [row[0] for row in cursor.fetchall()]
    else:
        raise ValueError(f'Unsupported database platform: {platform}')
    return columns

def generate_sql_query(platform,catalog,table,schema = ''):
    conn = establish_connection(platform,catalog+'centralized')

    dynamic_column_names = fetch_column_names(platform, catalog, table)
    if not dynamic_column_names:
        raise ValueError(f"No columns found for table '{table}' in database '{catalog}centralized'. The table might not exist or may not have been created successfully.")
    columns = dynamic_column_names.split(',')
    sql_query_parts = []

    rows = []

    for col in columns:
        print('"' + col.strip() + '" Analysing')
        if execute_count_query(catalog, table, col, platform, schema, conn) and meta_data_check(catalog, schema ,table, col, conn):
            sql_query_part = f"""
                    select
                        displayName as "Previous Job Columns",
                        RCRMFieldName as "RCRM Columns",
                        Remark as "RCRM Remarks",
                        '' as "Client Remarks",
                        maxLength as "Max Length",
                        data_type as "Data Type"
                        from {catalog}centralized.{schema}{'.' if schema!='' else ''}meta{table}
                        where fieldname='{col}'
            """
            with conn.cursor() as cursor:
                cursor.execute(sql_query_part)
                row = cursor.fetchall()
            print('"' + col.strip() + '" Analysed Successfully')
            rows = rows + row

        elif execute_count_query(catalog, table, col, platform, schema, conn):
            # print('in execute_count_query')
            displayCol = meta_displayname_check(catalog,table,schema,col,conn)
            # print('out of meta_displayname_check')
            formatted_col = f"{col} ({displayCol})" if displayCol.strip() else col
            specialremark = (
                "Please mention if required." 
                if displayCol.strip() or not col.startswith("custom") 
                else "Please mention its name if required."
            )

            if platform == 'SqlServer':    
                sql_query_part = f"""
                        SELECT 
                            trim('{formatted_col}') as "Privious Job Columns",
                            '' as "RCRM Columns",
                            concat((select iif(count(*)>50,concat(count(*),' records have data. {specialremark}\nData Example:\n'),concat('Only ',count(*),' records have data will skip. Please mention if required.\nData Example:\n')) from {catalog}centralized.dbo.{table} 
                            where nullif(nullif(cast("{col}" as nvarchar(max)),'0.00'),'0')!=''
                            ),(
                            select string_agg(concat(value,' (',count,')'),'\n') from (
                            select top(4) cast("{col}" as nvarchar(max)) as value,count(*) as count from {catalog}centralized.dbo.{table}
                            where nullif(nullif(cast("{col}" as nvarchar(max)),'0.00'),'0')!=''
                            group by cast("{col}" as nvarchar(max))
                            ) s
                            )) as "RCRM Remark",
                            '' as "Client Remark",
                            (select max(len(nullif(nullif(cast("{col}" as nvarchar(max)),'0.00'),'0'))) as lengths from 
                            {catalog}centralized.dbo.{table} ) as maxLength,
                            (select DATA_TYPE from information_schema.columns 
                            where Table_schema='{catalog}centralized' and TABLE_NAME='{table}' and
                            column_name='{col}') as data_type
                """
            elif platform == 'MySql':
                sql_query_part = f"""
                    SELECT 
                            trim('{formatted_col}') as "Privious Job Columns",
                            '' as "RCRM Columns",
                            concat((select concat(count(*),' records have data. {specialremark}\nData Example:\n') 
                            from {catalog}centralized.{table} 
                            where nullif(nullif(cast(`{col}` as CHAR),'0.0'),'0')!=''
                            ),(
                            select group_concat(concat(value,' (',count,')') separator '\n') from (
                            select cast(`{col}` as CHAR) as value,count(*) as count from {catalog}centralized.{table}
                            where nullif(nullif(cast(`{col}` as CHAR),'0.0'),'0')!=''
                            group by cast(`{col}` as CHAR)
                            order by count(*) desc
                            limit 4
                            ) s
                            )) as "RCRM Remark",
                            '' as "Client Remark",
                            (select max(char_length(nullif(nullif(cast(`{col}` as CHAR),'0.0'),'0'))) as lengths from 
                            {catalog}centralized.{table} ) as maxLength,
                            (select DATA_TYPE from information_schema.columns 
                            where Table_schema='{catalog}centralized' and TABLE_NAME='{table}' and
                            column_name='{col}') as data_type
                """

            with conn.cursor() as cursor:
                cursor.execute(sql_query_part)
                row = cursor.fetchall()
            print('"' + col.strip() + '" Analysed Successfully')
            rows=rows + row
        else :
            print('"' + col.strip() + '" Skipped because its empty')
    

    print(table," Analysis Successfully Completed.........................................................")
    columns = ['Previous Columns','RCRM Columns','RCRM Remarks','Client Remarks','Max Length','Data Type']
    return rows, columns

