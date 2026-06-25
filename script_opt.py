import os
from dotenv import load_dotenv
import pandas as pd
import pyodbc
import mysql.connector
import psycopg2
from openpyxl.styles import Font,Alignment
from openpyxl import Workbook
from create_temp_table import mainsqlsplit
import tkinter as tk
from tkinter import ttk,messagebox,PhotoImage
from getpass import getpass
import ctypes
import sys
import io
import time

# Load environment variables from .env file
load_dotenv()

class LogStream(io.StringIO):
    def __init__(self, text_widget):
        super().__init__()
        self.text_widget = text_widget

    def write(self, message):
        # Check if the text widget is enabled before writing
        if self.text_widget.cget('state') == tk.DISABLED:
            self.text_widget.config(state=tk.NORMAL)
        
        # Insert the message into the Text widget
        self.text_widget.insert(tk.END, message)
        # Scroll to the end of the Text widget
        self.text_widget.yview(tk.END)
        # Force the widget to update immediately
        self.text_widget.update_idletasks()

    def flush(self):
        # No need to implement flush for this example
        pass

# Function to clear logs
def clear_logs():
    log_text.config(state=tk.NORMAL)  # Allow editing
    log_text.delete(1.0, tk.END)  # Delete all text from the Text widget
    log_text.config(state=tk.DISABLED)  # Prevent further editing
    log_text.update_idletasks() 


def main(database_platform,database,catalog,table,export_filename):

    try:
        dynamic_column_names=''
        mainsqlsplit(table,database,database_platform)
        rows, columns= generate_sql_query(database_platform,dynamic_column_names,catalog,table)

        data = [list(row) for row in rows]
        df = pd.DataFrame(data, columns=columns)

        if not os.path.exists('Analysis Documents'):
            os.makedirs('Analysis Documents')

        with pd.ExcelWriter('Analysis Documents/'+export_filename+'.xlsx', engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Candidate')
            workbook = writer.book
            worksheet = writer.sheets['Candidate']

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
        print("Error:", e)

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
        return pyodbc.connect(f'DRIVER={{SQL Server}};SERVER=localhost;DATABASE={database};UID={os.getenv('SQL_SERVER_UID')};PWD={os.getenv('SQL_SERVER_PWD')}')
    elif platform == 'PostgreSQL':  
        return psycopg2.connect(dbname=database, user=os.getenv('POSTGRES_USER'), password=os.getenv('POSTGRES_PWD'), host='localhost', port='5432')
    elif platform == 'MySql':
        return mysql.connector.connect(host='localhost', database=database, user=os.getenv('MYSQL_USER'), password=os.getenv('MYSQL_PWD'))
    else:
        raise ValueError(f'Unsupported database platform: {platform}')

def execute_count_query(catalog, table, col, platform, conn):
    count_result=0
    if platform == 'SqlServer':
        cursor = conn.cursor()
        count_query = f"""
            SELECT COUNT(*) FROM {catalog}.dbo.temp_table_sqlserver
            where NULLIF(NULLIF(CAST("{col}" AS NVARCHAR(MAX)), '0.00'), '0') != ''
        """
        with conn.cursor() as cursor:
            cursor.execute(count_query)
            count_result = cursor.fetchone()[0]

    elif platform == 'MySql':
        cursor = conn.cursor()
        count_query = f"""
            SELECT COUNT(*) FROM {catalog}.temp_table_mysql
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

def fetch_column_names(platform, catalog, table, conn):
    if platform == 'SqlServer':
        cursor = conn.cursor()
        try:
            cursor.execute(f"""
                SELECT string_agg(column_name, ',')
                FROM information_schema.columns 
                WHERE Table_catalog='{catalog}' AND TABLE_SCHEMA='dbo' AND TABLE_NAME='temp_table_sqlserver'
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
                WHERE TABLE_SCHEMA='{catalog}' AND TABLE_NAME='temp_table_mysql'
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

def generate_sql_query(platform,dynamic_column_names,catalog,table):
    conn = establish_connection(platform,catalog)

    if dynamic_column_names == '':
        dynamic_column_names = fetch_column_names(platform, catalog, table, conn)
    columns = dynamic_column_names.split(',')
    sql_query_parts = []

    rows = []

    for col in columns:
        print('"' + col.strip() + '" Analysing')
        if execute_count_query(catalog, table, col, platform, conn):
            if platform == 'SqlServer':
                sql_query_part = f"""
                    SELECT 
                        trim('{col}') as "Privious Job Columns",
                        '' as "RCRM Columns",
                        concat((select iif(count(*)>50,concat(count(*),' records have data. Please mention if required.\nData Example:\n'),concat('Only ',count(*),' records have data will skip. Please mention if required.\nData Example:\n')) from {catalog}.dbo.temp_table_sqlserver 
                        where nullif(nullif(cast("{col}" as nvarchar(max)),'0.00'),'0')!=''
                        ),(
                        select string_agg(concat(value,' (',count,')'),'\n') from (
                        select top(4) cast("{col}" as nvarchar(max)) as value,count(*) as count from {catalog}.dbo.temp_table_sqlserver
                        where nullif(nullif(cast("{col}" as nvarchar(max)),'0.00'),'0')!=''
                        group by cast("{col}" as nvarchar(max))
                        ) s
                        )) as "RCRM Remark",
                        '' as "Client Remark",
                        (select max(len(nullif(nullif(cast("{col}" as nvarchar(max)),'0.00'),'0'))) as lengths from 
                        {catalog}.dbo.temp_table_sqlserver ) as maxLength,
                        (select DATA_TYPE from information_schema.columns 
                        where Table_catalog='{catalog}' and TABLE_SCHEMA='dbo' and TABLE_NAME='temp_table_sqlserver' and
                column_name='{col}') as data_type
                """
            elif platform == 'MySql':
                sql_query_part = f"""
                    SELECT 
                        trim('{col}') as `Previous Job Columns`,
                        '' as `RCRM Columns`,
                        CONVERT(CONCAT((SELECT CASE 
                                    WHEN COUNT(*) > 50 THEN CONCAT(COUNT(*), ' records have data. Please mention if required.\nData Example:\n')
                                    ELSE CONCAT('Only ', COUNT(*), ' records have data will skip. Please mention if required.\nData Example:\n')
                                END AS result_message FROM {catalog}.temp_table_mysql
                        where NULLIF(NULLIF(CAST(`{col}` AS CHAR), '0.00'), '0') != ''),(select GROUP_CONCAT(CONCAT(value,' (', count, ')') SEPARATOR '\n')
                        from (
                        select `{col}` as value,count(*) as count from {catalog}.temp_table_mysql
                        where nullif(nullif(cast(`{col}` as char),'0.00'),'0')!=''
                        group by `{col}` order by count(*) desc limit 4
                        ) s)) USING utf8) AS `RCRM REMARK`,
                        '' as `Client Remark`,
                        (SELECT MAX(LENGTH(NULLIF(NULLIF(CAST(`{col}` AS CHAR), '0.00'), '0'))) From {catalog}.temp_table_mysql )  AS maxLength,
                        (SELECT DATA_TYPE FROM information_schema.columns 
                        where TABLE_SCHEMA='{catalog}' AND TABLE_NAME='temp_table_mysql' AND COLUMN_NAME='{col}') AS data_type
                """
            elif platform == 'PostgreSQL':
                sql_query_part = f"""
                    SELECT 
                        trim('{col}') as "Previous Job Columns",
                        '' as "RCRM Columns",
                        CONCAT((SELECT CASE 
                                    WHEN COUNT(*) > 50 THEN CONCAT(COUNT(*), ' records have data. Please mention if required.\nData Example:\n')
                                    ELSE CONCAT('Only ', COUNT(*), ' records have data will skip. Please mention if required.\nData Example:\n')
                                END AS result_message FROM public.temp_table_postgresql
                        where NULLIF(NULLIF(CAST("{col}" AS CHAR), '0.00'), '0') != ''),(SELECT STRING_AGG(CONCAT(value, ' (', count, ')'), '\n')
						FROM (
						    SELECT "{col}" as value, COUNT(*) AS count
						    FROM public.temp_table_postgresql
						    where NULLIF(NULLIF(CAST("{col}" AS TEXT), '0.00'), '0') != ''
						    GROUP BY "{col}"
						    ORDER BY COUNT(*) DESC
						    LIMIT 4
						) s)) AS "RCRM REMARK",
                        '' as "Client Remark",
                        (SELECT MAX(LENGTH(NULLIF(NULLIF(CAST("{col}" AS CHAR), '0.00'), '0'))) From public.temp_table_postgresql)  AS maxLength,
                        (SELECT DATA_TYPE FROM information_schema.columns 
                        where TABLE_SCHEMA='public' AND TABLE_NAME='temp_table_postgresql' AND COLUMN_NAME='{col}') AS data_type
                """    

            with conn.cursor() as cursor:
                cursor.execute(sql_query_part)
                row = cursor.fetchall()
            print('"' + col.strip() + '" Analysed Successfully')
            rows=rows + row
        else :
            print('"' + col.strip() + '" Skipped because its empty')
    
    if platform == 'SqlServer':
        cursor.execute("DROP TABLE temp_table_sqlserver")
        conn.commit()
    elif platform == 'MySql':
        with conn.cursor() as cursor:
            cursor.execute("DROP TABLE temp_table_mysql")
            conn.commit()
    elif platform == 'PostgreSQL':
        with conn.cursor() as cursor:
            cursor.execute("DROP TABLE temp_table_postgresql")
            conn.commit()

    print("Analysis Successfully Completed.........................................................")
    columns = ['Previous Job Columns','RCRM Columns','RCRM Remarks','Client Remarks','Max Length','Data Type']
    return rows, columns

def run_main():
    # Retrieve values from Tkinter widgets
    database_platform = database_platform_var.get() 
    table = table_entry.get("1.0", tk.END)
    database = database_entry.get()
    # dynamic_column_names = dynamic_column_names_entry.get()
    filename = filename_entry.get()

    query_lower = table.lower()

    if ' as ' not in query_lower:
        # Show a warning popup
        messagebox.showwarning("Warning", "The query must include an alias using the ' AS ' keyword.")
    else:
        main(database_platform, database, database, table[:-1], filename)


# Create the main Tkinter window
root = tk.Tk()
root.title("Data Analysis Automation")
root.configure(bg='#2c3e50')
root.geometry("770x680")
icon = PhotoImage(file='logo.png')  # Load an image from a file to use as the window icon
root.iconphoto(True, icon)

# Create a frame to hold all the widgets
frame = tk.Frame(root, bg='#2c3e50')
frame.pack(expand=True, fill='both')

# Create labels and entry widgets for each parameter
tk.Label(frame, text="Database:", bg='#2c3e50', fg='#ecf0f1', font=('Helvetica', 10, 'bold')).grid(row=0, column=0, sticky="w", padx=10, pady=5)
database_entry = tk.Entry(frame, width=100, bg='#f0f4f8', fg='#2c3e50', font=('Helvetica', 8, 'bold'))
database_entry.grid(row=0, column=1)

tk.Label(frame, text="Tables:", bg='#2c3e50', fg='#ecf0f1', font=('Helvetica', 10, 'bold')).grid(row=2, column=0, sticky="w", padx=10, pady=5)
table_entry = tk.Text(frame, height=21, width=75, bg='#f0f4f8', fg='#2c3e50', font=('Helvetica', 11, 'bold'))
table_entry.grid(row=2, column=1)

tk.Label(frame, text="Export File Name:", bg='#2c3e50', fg='#ecf0f1', font=('Helvetica', 10, 'bold')).grid(row=5, column=0, sticky="w", padx=10, pady=5)
filename_entry = tk.Entry(frame, width=100, bg='#f0f4f8', fg='#2c3e50', font=('Helvetica', 8, 'bold'))
filename_entry.grid(row=5, column=1)

tk.Label(frame, text="Database Platform:", bg='#2c3e50', fg='#ecf0f1', font=('Helvetica', 10, 'bold')).grid(row=6, column=0, sticky="w", padx=10, pady=5)
database_platform_var = tk.StringVar(frame)
database_platform_var.set('SqlServer')  # Default value
platform_options = ttk.Combobox(frame, textvariable=database_platform_var, values=['SqlServer', 'MySql', 'PostgreSQL'], width=97)
platform_options.grid(row=6, column=1)

# Create a button to run the main function
run_button = tk.Button(frame,
                       text="Run",
                       command=run_main,
                       width=30,
                       bg='#000111',
                       fg='#ffffff',
                       font=('Helvetica', 10, 'bold'),
                       relief='raised',
                       bd=4,
                       padx=10,
                       pady=4,
                       highlightbackground='#ffffff',
                       highlightthickness=2)

run_button.grid(row=7, column=0, columnspan=2, padx=10, pady=5)

log_text = tk.Text(frame, wrap=tk.WORD, height=5, width=80, bg='#000000', fg='#ff0000', font=('Courier', 10))
log_text.grid(row=8, column=0, columnspan=2, padx=10, pady=5, sticky="nsew")

# Configure grid to expand properly
frame.grid_rowconfigure(8, weight=1)
frame.grid_columnconfigure(1, weight=1)

# Apply console-like styling to the Text widget
log_text.tag_configure('red_text', foreground='#ff0000')
log_text.configure(insertbackground='white')

# Button to clear logs
clear_button = tk.Button(frame, text="Clear Logs", command=clear_logs, bg='#ff0000', fg='#ffffff')
clear_button.grid(row=9, column=0, columnspan=2, padx=10, pady=5)

log_stream = LogStream(log_text)
sys.stdout = log_stream
sys.stderr = log_stream

# Start the Tkinter event loop
root.mainloop()


# # Create the main Tkinter window
# root = tk.Tk()
# root.title("Data Analysis Automation")
# root.configure(bg='#2c3e50')
# root.geometry("770x680")
# icon = PhotoImage(file='logo.png')  # Load an image from a file to use as the window icon
# root.iconphoto(True, icon) 


# # Create labels and entry widgets for each parameter
# tk.Label(root, text="Database:", bg='#2c3e50', fg='#ecf0f1', font=('Helvetica', 10, 'bold')).grid(row=0, column=0, sticky="w", padx=10, pady=5)
# database_entry = tk.Entry(root, width=100, bg='#f0f4f8', fg='#2c3e50',  font=('Helvetica', 8, 'bold'))
# database_entry.grid(row=0, column=1)

# tk.Label(root, text="Tables:", bg='#2c3e50', fg='#ecf0f1', font=('Helvetica', 10, 'bold')).grid(row=2, column=0, sticky="w", padx=10, pady=5)
# table_entry = tk.Text(root, height=21, width=75, bg='#f0f4f8', fg='#2c3e50',  font=('Helvetica', 11, 'bold'))
# table_entry.grid(row=2, column=1)

# tk.Label(root, text="Export File Name:", bg='#2c3e50', fg='#ecf0f1', font=('Helvetica', 10, 'bold')).grid(row=5, column=0, sticky="w", padx=10, pady=5)
# filename_entry = tk.Entry(root, width=100, bg='#f0f4f8', fg='#2c3e50',  font=('Helvetica', 8, 'bold'))
# filename_entry.grid(row=5, column=1)

# tk.Label(root, text="Database Platform:", bg='#2c3e50', fg='#ecf0f1', font=('Helvetica', 10, 'bold')).grid(row=6, column=0, sticky="w", padx=10, pady=5)
# database_platform_var = tk.StringVar(root)
# database_platform_var.set('SqlServer')  # Default value
# platform_options = ttk.Combobox(root, textvariable=database_platform_var, values=['SqlServer', 'MySql','PostgreSQL'], width=97)
# platform_options.grid(row=6, column=1)

# # Create a button to run the main function
# run_button = tk.Button(root,
#                        text="Run",
#                        command=run_main,
#                        width=30,
#                        bg='#000111',  # Bright Blue background
#                        fg='#ffffff',  # White text color
#                        font=('Helvetica', 10, 'bold'),  # Bold font
#                        relief='raised',  # Raised border style
#                        bd=4,  # Border width
#                        padx=10,  # Horizontal padding
#                        pady=4,  # Vertical padding
#                        highlightbackground='#ffffff',  # Border color when focused
#                        highlightthickness=2)  # Border thickness when focused

# run_button.grid(row=7, column=0, columnspan=2, padx=10, pady=5)

# log_text = tk.Text(root, wrap=tk.WORD, height=5, width=80, bg='#000000', fg='#ff0000', font=('Courier', 10))
# log_text.grid(row=8, column=0, columnspan=2, padx=10, pady=5, sticky="nsew")

# # Apply console-like styling to the Text widget
# log_text.tag_configure('red_text', foreground='#ff0000')
# log_text.configure(insertbackground='white')


# # Button to clear logs
# clear_button = tk.Button(root, text="Clear Logs", command=clear_logs, bg='#ff0000', fg='#ffffff')
# clear_button.grid(row=9, column=0, columnspan=2, padx=10, pady=5)

# log_stream = LogStream(log_text)
# sys.stdout = log_stream
# sys.stderr = log_stream


# # Start the Tkinter event loop
# root.mainloop()



