import os
from dotenv import load_dotenv
import re
import pyodbc
import mysql.connector
import psycopg2
from mysql.connector import Error

load_dotenv()

def format_select_query(query):
    # Use a case-insensitive regular expression to match the SELECT clause
    select_pattern = re.compile(r'(?i)\bselect\s+(.*?)\s+from\b', re.DOTALL)
    
    # Find and format the columns part of the query
    match = select_pattern.search(query)
    if match:
        columns_part = match.group(1)
        # Replace column names with the format `column_name as 'column_name'`
        formatted_columns = re.sub(
            r'\b(\w+(\.\w+)?)\b',
            lambda m: f"{m.group(1)} as \"{m.group(1).replace('.','_')}\"",
            columns_part,
            flags=re.IGNORECASE
        )
        # Replace the old columns part with the new formatted columns part
        formatted_query = query.replace(columns_part, formatted_columns)
        return formatted_query
    else:
        return query

def establish_connection2(platform,database=''):
    if platform == 'SqlServer':
        return pyodbc.connect(f'DRIVER={{/usr/local/lib/libmsodbcsql.17.dylib}};SERVER=localhost;DATABASE={database};UID={os.getenv('SQL_SERVER_UID')};PWD={os.getenv('SQL_SERVER_PWD')}')
    elif platform == 'PostgreSQL':  
        return psycopg2.connect(dbname=database, user=os.getenv('POSTGRES_USER'), password=os.getenv('POSTGRES_PWD'), host='localhost', port='5432')
    elif platform == 'MySql':
        return mysql.connector.connect(host='localhost', database=database, user=os.getenv('MYSQL_USER'), password=os.getenv('MYSQL_PWD'),auth_plugin='mysql_native_password')
    else:
        raise ValueError(f'Unsupported database platform: {platform}')


# Function to extract table names and aliases from SQL query
def extract_table_details(query):
    # Extract tables and their aliases
    table_alias_pattern = r'(?:FROM|JOIN)\s+([a-zA-Z0-9_\.]+)\s+AS\s+([a-zA-Z0-9_]+)|(?:FROM|JOIN)\s+([a-zA-Z0-9_\.]+)|(?:JOIN)\s+([a-zA-Z0-9_\.]+)'
    matches = re.findall(table_alias_pattern, query, re.IGNORECASE)
    
    tables = {}
    for match in matches:
        if match[1]:  # Table with alias
            tables[match[1]] = match[0]
        elif match[2]:  # Table without alias
            tables[match[2]] = match[2]
        elif match[3]:  # JOIN table without alias
            tables[match[3]] = match[3]
    
    # Extract JOIN type and ON clause
    join_type = re.search(r'INNER\s+JOIN|LEFT\s+JOIN|RIGHT\s+JOIN|JOIN', query, re.IGNORECASE)
    on_clause = re.search(r'ON\s+[^\s]+', query, re.IGNORECASE)
    
    return tables, join_type.group(0) if join_type else 'JOIN', on_clause.group(0) if on_clause else ''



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

# Function to generate the CREATE TABLE statement
def generate_create_table_statement(query, table_columns, table_aliases, platform):
    # Preserve everything from the original query
    from_clause_index = query.upper().find('FROM')
    if from_clause_index == -1:
        raise ValueError("No FROM clause found in the query")

    # Extract the portion of the query starting from FROM
    original_select_part = query[from_clause_index:]
    
    # Prepare the SELECT part of the new CREATE TABLE statement with aliased columns
    select_columns = []
    for alias, table in table_aliases.items():
        for column in table_columns.get(table, []):
            alias_column = f"{alias}.{column}"
            if platform == 'MySql':
                select_columns.append(f"{alias}.{column} AS `{alias_column}`")
            else:
                select_columns.append(f"{alias}.{column} AS \"{alias_column}\"")
    
    # Construct the full CREATE TABLE statement
    if platform == 'SqlServer':
        create_table_statement = "SELECT\n"
        create_table_statement += ",\n".join(select_columns)
        create_table_statement += "\ninto dbo.temp_table_sqlserver"
        create_table_statement += f"\n{original_select_part}"
    elif platform == 'PostgreSQL':  
        create_table_statement = "CREATE TABLE public.temp_table_postgresql AS SELECT\n"
        create_table_statement += ",\n".join(select_columns)
        create_table_statement += f"\n{original_select_part}"
    elif platform == 'MySql':
        create_table_statement = "CREATE TABLE temp_table_mysql AS SELECT\n"
        create_table_statement += ",\n".join(select_columns)
        create_table_statement += f"\n{original_select_part}"
    else:
        raise ValueError(f'Unsupported database platform: {platform}')

    return create_table_statement

# Main function
def mainsqlsplit(query,catalog,platform):
    connection = establish_connection2(platform,catalog)
    cursor = connection.cursor()
    try:

        # Extract table details and JOIN information
        table_aliases, join_type, on_clause = extract_table_details(query)
        
        # Fetch columns for each table
        if ' *' in query:
            if platform == 'MySql':
                columns_by_table = {}
                for alias, full_table in table_aliases.items():
                    schema, table_name = full_table.split('.') if '.' in full_table else (None, full_table)
                    columns = get_table_columns(cursor, table_name,platform,catalog,schema)
                    columns_by_table[full_table] = columns
            elif platform == 'SqlServer':
                columns_by_table = {}
                for alias, full_table in table_aliases.items():
                    dbname, schema, table_name = full_table.split('.') if '.' in full_table else (None, None, full_table)
                    columns = get_table_columns(cursor, table_name,platform,catalog,schema)
                    columns_by_table[full_table] = columns
            elif platform == 'PostgreSQL':  
                columns_by_table = {}
                for alias, full_table in table_aliases.items():
                    schema, table_name = full_table.split('.') if '.' in full_table else (None, full_table)
                    columns = get_table_columns(cursor, table_name,platform,catalog,schema)
                    columns_by_table[full_table] = columns
            else:
                raise ValueError(f'Unsupported database platform: {platform}')
            # Generate the CREATE TABLE statement
            create_table_statement = generate_create_table_statement(query, columns_by_table, table_aliases,platform)
        else:
            if platform == 'MySql':
                create_table_statement = "CREATE TABLE temp_table_mysql AS \n" + format_select_query(query)
            elif platform == 'SqlServer':
                replacement = "\ninto dbo.temp_table_sqlserver\nfrom"
                create_table_statement = re.sub(r'\bfrom\b', replacement, format_select_query(query), flags=re.IGNORECASE)
            elif platform == 'PostgreSQL':
                create_table_statement = "CREATE TABLE public.temp_table_postgresql AS \n" + format_select_query(query)
            else:
                raise ValueError(f'Unsupported database platform: {platform}')
        
        if platform == 'MySql':
            cursor.execute("drop table if exists temp_table_mysql")
        elif platform == 'SqlServer':
            cursor.execute("drop table if exists dbo.temp_table_sqlserver")
        elif platform == 'PostgreSQL':
            cursor.execute("drop table if exists public.temp_table_postgresql")

        cursor.execute(create_table_statement)
        connection.commit()
    
    except Error as e:
        print(f"Error: {e}")
    
    finally:
        # if connection.is_connected():
        cursor.close()
        connection.close()
