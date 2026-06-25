import os
from dotenv import load_dotenv
import re
import pyodbc
import mysql.connector
import psycopg2
from mysql.connector import Error
import pandas as pd

load_dotenv()

def establish_connection2(platform,database=''):
    if platform == 'SqlServer':
        return pyodbc.connect(f'DRIVER={{/usr/local/lib/libmsodbcsql.17.dylib}};SERVER=localhost;DATABASE={database};UID={os.getenv('SQL_SERVER_UID')};PWD={os.getenv('SQL_SERVER_PWD')}')
    elif platform == 'PostgreSQL':  
        return psycopg2.connect(dbname=database, user=os.getenv('POSTGRES_USER'), password=os.getenv('POSTGRES_PWD'), host='localhost', port='5432')
    elif platform == 'MySql':
        return mysql.connector.connect(host='localhost', database=database, user=os.getenv('MYSQL_USER'), password=os.getenv('MYSQL_PWD'),auth_plugin='mysql_native_password')
    else:
        raise ValueError(f'Unsupported database platform: {platform}')

def candidate_metadata_insert(catalog, candidatefilter):
    connection = establish_connection2('MySql',catalog)
    cursor = connection.cursor()

    phone = f"""

        INSERT INTO {catalog}centralized.metaCandidate
        SELECT 
            'number',
            'number',
            'contactnumber',
            CONCAT(
                (SELECT COUNT(DISTINCT data_item_id) 
                FROM phone 
                WHERE data_item_type = 100 
                AND number NOT REGEXP '[0-9]+'),
                ' records have invalid data. We will skip these.
                ',
                (SELECT COUNT(*) 
                FROM (
                    SELECT data_item_id, ROW_NUMBER() OVER(PARTITION BY data_item_id ORDER BY date_created DESC) rwn
                    FROM phone
                    WHERE data_item_type = 100
                ) AS sub
                WHERE rwn = 2),
                ' candidates have multiple phone numbers. Should we keep 1 phone number in native phone field and rest in a custom field comma-separated? Please specify.'
            ),
            '0',
            '';
    """

    cursor.execute(phone)
    connection.commit()
 
    somebasicdetails = f"""
    insert into {catalog}centralized.metaCandidate
    select 'a.candidate_id', 'a.candidate_id','','Used for migration internally.','0',''
    UNION
    select 'a.first_Name','a.first_Name','firstname',
            concat(
            (select count(*) FROM {catalog}centralized.candidate
            where (`a.first_Name`='' or `a.first_Name` is null) and (`a.last_Name`='' or `a.last_Name` is null)),
            ' records have blank first and last name. Please mention default name if required.'
            ),
            (select max(char_length(`a.first_Name`)) FROM {catalog}centralized.candidate)
            ,'text'
    UNION
    select 'a.last_name','a.last_name','lastname',
            '',
            (select max(char_length(`a.last_Name`)) FROM {catalog}centralized.candidate)
            ,'text'
    UNION
    select 'a.owner', 'a.owner','ownerid','Please mention a default owner.','0',''
    UNION
    select 'a.entered_by', 'a.entered_by','createdby,updatedby','','0',''
    UNION
    select 'a.date_created', 'a.date_created','createdon','','0',''
    UNION
    select 'a.date_modified', 'a.date_modified','updatedon','','0',''
    UNION
    select 'a.source', 'a.source','source (text field)','Please mention if dropdown field is required.','0',''
    UNION
    select 'a.title', 'a.title','position','',(SELECT MAX(CHAR_LENGTH(`a.title`)) from {catalog}centralized.candidate),''
    UNION
    select 'primary_email', 'primary_email','emailid','We will skip invalid records.','0',''
    """

    cursor.execute(somebasicdetails)
    connection.commit()

    address = f"""
    INSERT INTO {catalog}centralized.metaCandidate
    WITH primaryA AS (
    SELECT
        `a.address` address, `a.city` city, `a.state` state, bc.name AS country, `a.zip` zip
    FROM {catalog}centralized.candidate
    LEFT JOIN {catalog}.country bc ON bc.Country_Id = candidate.`a.country_ID`
    WHERE `a.address` != '' AND `a.city` != '' AND `a.state` != '' AND bc.name != '' AND `a.zip` != ''
    LIMIT 1
    ),
    secondaryA AS (
        SELECT
            `a.address` address, `a.city` city, `a.state` state, bc.name AS country, `a.zip` zip
        FROM {catalog}centralized.candidate
        LEFT JOIN {catalog}.country bc ON bc.Country_Id = candidate.`a.country_ID`
        ORDER BY LENGTH(CONCAT(`a.address`, `a.city`, `a.state`, bc.name, `a.zip`)) DESC
        LIMIT 1
    ),
    example AS (
        SELECT * FROM primaryA
        UNION
        SELECT * FROM secondaryA
        LIMIT 1
    ),
    remark_cte AS (
        SELECT
            CONCAT(
                'We will concat all fields and add in full address field and city,state,country in their respective columns.\n\nExample:\n',
                'Address: ', COALESCE(address, ''), '\n',
                'City: ', COALESCE(city, ''), '\n',
                'State: ', COALESCE(state, ''), '\n',
                'Country: ', COALESCE(country, ''), '\n',
                'Zip: ', COALESCE(zip, ''), '\n',
                '\nWe will store it as:\n',
                'Full Address: ', CONCAT_WS(', ', COALESCE(address, ''), COALESCE(city, ''), COALESCE(state, ''), COALESCE(country, ''), COALESCE(zip, '')), '\n',
                'City: ', COALESCE(city, ''), '\n',
                'State: ', COALESCE(state, ''), '\n',
                'Country: ', COALESCE(country, '')
            ) AS remark
        FROM example
    )
    SELECT 
        'a.address' AS field_id, 'address' AS field_name, 'address/city/state/country/postal_code' AS mapping,
        r.remark, (SELECT MAX(CHAR_LENGTH(`a.address`)) from {catalog}centralized.candidate) AS maxLength, '' AS data_type
    FROM remark_cte r

    UNION ALL

    SELECT 
        'a.city', 'city', 'address/city/state/country/postal_code',
        r.remark, (SELECT MAX(CHAR_LENGTH(`a.city`)) from {catalog}centralized.candidate), ''
    FROM remark_cte r

    UNION ALL

    SELECT 
        'a.state', 'state', 'address/city/state/country/postal_code',
        r.remark, (SELECT MAX(CHAR_LENGTH(`a.state`)) from {catalog}centralized.candidate), ''
    FROM remark_cte r

    UNION ALL

    SELECT 
        'a.country_ID', 'country_ID', 'address/city/state/country/postal_code',
        r.remark, '0', ''
    FROM remark_cte r

    UNION ALL

    SELECT 
        'a.zip', 'zip', 'address/city/state/country/postal_code',
        r.remark, (SELECT MAX(CHAR_LENGTH(`a.zip`)) from {catalog}centralized.candidate), ''
    FROM remark_cte r

    """
    cursor.execute(address)
    connection.commit()
    
def company_metadata_insert(catalog,companyfilter):
    connection = establish_connection2('MySql',catalog)
    cursor = connection.cursor()

    phone = f"""

        INSERT INTO {catalog}centralized.metaCompany
        SELECT 
            'number',
            'number',
            '',
            CONCAT(
                (SELECT COUNT(DISTINCT data_item_id) 
                FROM phone 
                WHERE data_item_type = 200 
                AND number NOT REGEXP '[0-9]+'),
                ' records have invalid data. We will skip these.
                ',
                (SELECT COUNT(*) 
                FROM (
                    SELECT data_item_id, ROW_NUMBER() OVER(PARTITION BY data_item_id ORDER BY date_created DESC) rwn
                    FROM phone
                    WHERE data_item_type = 200
                ) AS sub
                WHERE rwn = 2),
                ' companies have multiple phone numbers. Should we keep 1 phone number in a separate custom field and rest in another custom field comma-separated? Please specify.'
            ),
            '0',
            '';
    """

    cursor.execute(phone)
    connection.commit()

    somebasicdetails = f"""
    insert into {catalog}centralized.metaCompany
    select 'a.company_id','company_id','','Used for migration internally.','0',''
    union
    select 'a.name','name','companyname','','0',''
    union
    select 'a.Parent_Company_ID','Parent_Company_ID','parentCompany','RCRM allows upto 2-tier heirarchy for parent-child relation.
    please mention if not required.','0',''
    UNION
    select 'a.owner', 'owner','ownerid','Please mention a default owner.','0',''
    UNION
    select 'a.entered_by', 'entered_by','createdby,updatedby','','0',''
    UNION
    select 'a.date_created', 'date_created','createdon','','0',''
    UNION
    select 'a.date_modified', 'date_modified','updatedon','','0',''
    """

    cursor.execute(somebasicdetails)
    connection.commit()

    address = f"""
    INSERT INTO {catalog}centralized.metaCompany
    WITH primaryA AS (
    SELECT
        `a.address` address, `a.city` city, `a.state` state, bc.name AS country, `a.zip` zip
    FROM {catalog}centralized.company
    LEFT JOIN {catalog}.country bc ON bc.Country_Id = company.`a.country_ID`
    WHERE `a.address` != '' AND `a.city` != '' AND `a.state` != '' AND bc.name != '' AND `a.zip` != ''
    LIMIT 1
    ),
    secondaryA AS (
        SELECT
            `a.address` address, `a.city` city, `a.state` state, bc.name AS country, `a.zip` zip
        FROM {catalog}centralized.company
        LEFT JOIN {catalog}.country bc ON bc.Country_Id = company.`a.country_ID`
        ORDER BY LENGTH(CONCAT(`a.address`, `a.city`, `a.state`, bc.name, `a.zip`)) DESC
        LIMIT 1
    ),
    example AS (
        SELECT * FROM primaryA
        UNION
        SELECT * FROM secondaryA
        LIMIT 1
    ),
    remark_cte AS (
        SELECT
            CONCAT(
                'We will concat all fields and add in full address field and city,state,country in their respective columns.\n\nExample:\n',
                'Address: ', COALESCE(address, ''), '\n',
                'City: ', COALESCE(city, ''), '\n',
                'State: ', COALESCE(state, ''), '\n',
                'Country: ', COALESCE(country, ''), '\n',
                'Zip: ', COALESCE(zip, ''), '\n',
                '\nWe will store it as:\n',
                'Full Address: ', CONCAT_WS(', ', COALESCE(address, ''), COALESCE(city, ''), COALESCE(state, ''), COALESCE(country, ''), COALESCE(zip, '')), '\n',
                'City: ', COALESCE(city, ''), '\n',
                'State: ', COALESCE(state, ''), '\n',
                'Country: ', COALESCE(country, '')
            ) AS remark
        FROM example
    )
    SELECT 
        'a.address' AS field_id, 'address' AS field_name, 'address/city/state/country/postal_code' AS mapping,
        r.remark, (SELECT MAX(CHAR_LENGTH(`a.address`)) from {catalog}centralized.company) AS maxLength, '' AS data_type
    FROM remark_cte r

    UNION ALL

    SELECT 
        'a.city', 'city', 'address/city/state/country/postal_code',
        r.remark, (SELECT MAX(CHAR_LENGTH(`a.city`)) from {catalog}centralized.company), ''
    FROM remark_cte r

    UNION ALL

    SELECT 
        'a.state', 'state', 'address/city/state/country/postal_code',
        r.remark, (SELECT MAX(CHAR_LENGTH(`a.state`)) from {catalog}centralized.company), ''
    FROM remark_cte r

    UNION ALL

    SELECT 
        'a.country_ID', 'country_ID', 'address/city/state/country/postal_code',
        r.remark, '0', ''
    FROM remark_cte r

    UNION ALL

    SELECT 
        'a.zip', 'zip', 'address/city/state/country/postal_code',
        r.remark, (SELECT MAX(CHAR_LENGTH(`a.zip`)) from {catalog}centralized.company), ''
    FROM remark_cte r
    """
    cursor.execute(address)
    connection.commit()

def contact_metadata_insert(catalog,contactfilter):	
    connection = establish_connection2('MySql',catalog)
    cursor = connection.cursor()

    phone = f"""

    INSERT INTO {catalog}centralized.metaContact
    SELECT 
        'number',
        'number',
        'contactnumber',
        CONCAT(
            (SELECT COUNT(DISTINCT data_item_id) 
            FROM phone 
            WHERE data_item_type = 300 
            AND number NOT REGEXP '[0-9]+'),
            ' records have invalid data. We will skip these.
            ',
            (SELECT COUNT(*) 
            FROM (
                SELECT data_item_id, ROW_NUMBER() OVER(PARTITION BY data_item_id ORDER BY date_created DESC) rwn
                FROM phone
                WHERE data_item_type = 300
            ) AS sub
            WHERE rwn = 2),
            ' contact have multiple phone numbers. Should we keep 1 phone number in native phone field and rest in a custom field comma-separated? Please specify.'
        ),
        '0',
        '';
    """

    cursor.execute(phone)
    connection.commit()

    somebasicdetails = f"""
    insert into {catalog}centralized.metaContact
    select 'a.contact_id','contact_id','','Used for migration.','0',''
    UNION
    select 'a.company_id','company_id','company','Used to map contact with company.','0',''
    UNION
	select 'a.first_name','a.first_name','firstname',
            concat(
            (select count(*) FROM {catalog}centralized.contact
            where (`a.first_Name`='' or `a.first_Name` is null) and (`a.last_Name`='' or `a.last_Name` is null)),
            ' records have blank first and last name. Please mention default name if required.'
            ),
            (select max(char_length(`a.first_Name`)) FROM {catalog}centralized.contact)
            ,'text'
    UNION
    select 'a.last_Name','last_Name','lastname',
            '',
            (select max(char_length(`a.last_Name`)) FROM {catalog}centralized.contact)
            ,'text'
    UNION
    select 'a.owner', 'owner','ownerid','Please mention a default owner.','0',''
    UNION
    select 'a.entered_by', 'entered_by','createdby,updatedby','','0',''
    UNION
    select 'a.date_created', 'date_created','createdon','','0',''
    UNION
    select 'a.date_modified', 'date_modified','updatedon','','0',''
    UNION
    select 'primary_email', 'primary_email','email','We will skip invalid records.','0',''
    """

    cursor.execute(somebasicdetails)
    connection.commit()

    address = f"""
    INSERT INTO {catalog}centralized.metaContact
    WITH primaryA AS (
    SELECT
        `a.address` address, `a.city` city, `a.state` state, bc.name AS country, `a.zip` zip
    FROM {catalog}centralized.Contact
    LEFT JOIN {catalog}.country bc ON bc.Country_Id = Contact.`a.country_ID`
    WHERE `a.address` != '' AND `a.city` != '' AND `a.state` != '' AND bc.name != '' AND `a.zip` != ''
    LIMIT 1
    ),
    secondaryA AS (
        SELECT
            `a.address` address, `a.city` city, `a.state` state, bc.name AS country, `a.zip` zip
        FROM {catalog}centralized.Contact
        LEFT JOIN {catalog}.country bc ON bc.Country_Id = Contact.`a.country_ID`
        ORDER BY LENGTH(CONCAT(`a.address`, `a.city`, `a.state`, bc.name, `a.zip`)) DESC
        LIMIT 1
    ),
    example AS (
        SELECT * FROM primaryA
        UNION
        SELECT * FROM secondaryA
        LIMIT 1
    ),
    remark_cte AS (
        SELECT
            CONCAT(
                'We will concat all fields and add in full address field and city,state,country in their respective columns.\n\nExample:\n',
                'Address: ', COALESCE(address, ''), '\n',
                'City: ', COALESCE(city, ''), '\n',
                'State: ', COALESCE(state, ''), '\n',
                'Country: ', COALESCE(country, ''), '\n',
                'Zip: ', COALESCE(zip, ''), '\n',
                '\nWe will store it as:\n',
                'Full Address: ', CONCAT_WS(', ', COALESCE(address, ''), COALESCE(city, ''), COALESCE(state, ''), COALESCE(country, ''), COALESCE(zip, '')), '\n',
                'City: ', COALESCE(city, ''), '\n',
                'State: ', COALESCE(state, ''), '\n',
                'Country: ', COALESCE(country, '')
            ) AS remark
        FROM example
    )
    SELECT 
        'a.address' AS field_id, 'address' AS field_name, 'address/city/state/country/postal_code' AS mapping,
        r.remark, (SELECT MAX(CHAR_LENGTH(`a.address`)) from {catalog}centralized.contact) AS maxLength, '' AS data_type
    FROM remark_cte r

    UNION ALL

    SELECT 
        'a.city', 'city', 'address/city/state/country/postal_code',
        r.remark, (SELECT MAX(CHAR_LENGTH(`a.city`)) from {catalog}centralized.contact), ''
    FROM remark_cte r

    UNION ALL

    SELECT 
        'a.state', 'state', 'address/city/state/country/postal_code',
        r.remark, (SELECT MAX(CHAR_LENGTH(`a.state`)) from {catalog}centralized.contact), ''
    FROM remark_cte r

    UNION ALL

    SELECT 
        'a.country_ID', 'country_ID', 'address/city/state/country/postal_code',
        r.remark, '0', ''
    FROM remark_cte r

    UNION ALL

    SELECT 
        'a.zip', 'zip', 'address/city/state/country/postal_code',
        r.remark, (SELECT MAX(CHAR_LENGTH(`a.zip`)) from {catalog}centralized.contact), ''
    FROM remark_cte r

    """
    cursor.execute(address)
    connection.commit()

def job_metadata_insert(catalog,jobfilter):	
    connection = establish_connection2('MySql',catalog)
    cursor = connection.cursor()


    somebasicdetails = f"""
    insert into {catalog}centralized.metaJob
    select 'a.joborder_id','joborder_id','','Used for migration.','0',''
    UNION
    select 'a.contact_id','contact_id','','Required to map job with contact.','0',''
    UNION
    select 'a.company_id','company_id','','Required to map job with company.','0',''
    UNION
    select 'a.description','description','jdtext','',(SELECT MAX(CHAR_LENGTH(`a.description`)) from {catalog}centralized.job),'' 
    UNION
    select 'a.title','title','job_title','',(SELECT MAX(CHAR_LENGTH(`a.title`)) from {catalog}centralized.job),'' 
    UNION
    select 'a.openings','openings','noofopenings','',(SELECT MAX(CHAR_LENGTH(`a.openings`)) from {catalog}centralized.job),''
    UNION
    select 'a.owner', 'owner','ownerid','Please mention a default owner.','0',''
    UNION
    select 'a.entered_by', 'entered_by','createdby,updatedby','','0',''
    UNION
    select 'a.date_created', 'date_created','createdon','','0',''
    UNION
    select 'a.date_modified', 'date_modified','updatedon','','0',''
    """

    cursor.execute(somebasicdetails)
    connection.commit()

    address = f"""
    INSERT INTO {catalog}centralized.metaJob
    WITH primaryA AS (
    SELECT
         `a.city` city, `a.state` state, bc.name AS country, `a.zip` zip
    FROM {catalog}centralized.job
    LEFT JOIN {catalog}.country bc ON bc.Country_Id = job.`a.country_ID`
    WHERE `a.city` != '' AND `a.state` != '' AND bc.name != '' AND `a.zip` != ''
    LIMIT 1
    ),
    secondaryA AS (
        SELECT
             `a.city` city, `a.state` state, bc.name AS country, `a.zip` zip
        FROM {catalog}centralized.job
        LEFT JOIN {catalog}.country bc ON bc.Country_Id = job.`a.country_ID`
        ORDER BY LENGTH(CONCAT( `a.city`, `a.state`, bc.name, `a.zip`)) DESC
        LIMIT 1
    ),
    example AS (
        SELECT * FROM primaryA
        UNION
        SELECT * FROM secondaryA
        LIMIT 1
    ),
    remark_cte AS (
        SELECT
            CONCAT(
                'We will concat all fields and add in full address field and city,state,country in their respective columns.\n\nExample:\n',
                'City: ', COALESCE(city, ''), '\n',
                'State: ', COALESCE(state, ''), '\n',
                'Country: ', COALESCE(country, ''), '\n',
                'Zip: ', COALESCE(zip, ''), '\n',
                '\nWe will store it as:\n',
                'Full Address: ', CONCAT_WS(', ', COALESCE(city, ''), COALESCE(state, ''), COALESCE(country, ''), COALESCE(zip, '')), '\n',
                'City: ', COALESCE(city, ''), '\n',
                'State: ', COALESCE(state, ''), '\n',
                'Country: ', COALESCE(country, '')
            ) AS remark
        FROM example
    )
    SELECT 
        'a.city' AS field_id, 'city'AS field_name, 'city/state/country/postal_code' AS mapping,
        r.remark, (SELECT MAX(CHAR_LENGTH(`a.city`)) from {catalog}centralized.job)  AS maxLength, '' AS data_type
    FROM remark_cte r

    UNION ALL

    SELECT 
        'a.state', 'state', 'city/state/country/postal_code',
        r.remark, (SELECT MAX(CHAR_LENGTH(`a.state`)) from {catalog}centralized.job), ''
    FROM remark_cte r

    UNION ALL

    SELECT 
        'a.country_ID', 'country_ID', 'city/state/country/postal_code',
        r.remark, '0', ''
    FROM remark_cte r

    UNION ALL

    SELECT 
        'a.zip', 'zip', 'city/state/country/postal_code',
        r.remark, (SELECT MAX(CHAR_LENGTH(`a.zip`)) from {catalog}centralized.job), ''
    FROM remark_cte r
    """
    cursor.execute(address)
    connection.commit()

def assignment_metadata_insert(catalog,assignmentfilter):	
    connection = establish_connection2('MySql',catalog)
    cursor = connection.cursor()

    somebasicdetails = f"""
    insert into {catalog}centralized.metaAssignment
    select 'a.joborder_id','a.joborder_id','Job','Required to map assignment with job.','0',''
    UNION
    select 'candidate_id','candidate_id','Candidate','Required to map assignment with Candidate.','0',''
    UNION
    select 'added_by', 'added_by','ownerid, createdby, updatedby','Please mention default owner.','0','' 
    UNION 
    select 'a.Date_Created','Date_Created','createdon','','0',''
    UNION
    select 'a.date_modified','date_modified','updatedon, stagedate','Will keep createdon date as updatedon when it is empty.','0','date'
    UNION 
    select 'title','title','candidatestatusid','Please provide mapping in Hiring Stage sheet.','0',''
    """

    cursor.execute(somebasicdetails)
    connection.commit()

def note_metadata_insert(catalog):	
    connection = establish_connection2('MySql',catalog)
    cursor = connection.cursor()

    somebasicdetails = f"""
    insert into {catalog}centralized.metaNote
    select 'data_item_id','data_item_id','candidate, contact, company, job','Required to map note with entities.','0',''
    UNION
    select 'notes', 'notes','description','A note in RCRM have a UI limit of 10000 characters.',(SELECT MAX(CHAR_LENGTH(notes)) from {catalog}centralized.note),''
    UNION
    select 'entered_by', 'entered_by','createdby,updatedby,ownerid','Please mention a default owner.','0',''
    UNION
    select 'type', 'type','notetype','Please provide mapping in note type mapping sheet.','0',''   
    UNION 
    select 'date_created','date_created','createdon','','0',''
    UNION
    select 'date_modified','date_modified','updatedon','Will keep createdon as updatedon when it is empty.','0','date'
    UNION 
    select 'joborder_id','joborder_id','Job','We will associate the notes with jobs.','0',''
    """

    cursor.execute(somebasicdetails)
    connection.commit()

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
        query = f"SELECT column_name FROM information_schema.columns where Table_catalog='{catalog}' AND TABLE_SCHEMA='{schema}' AND TABLE_NAME='{table}' and DATA_TYPE !='timestamp'"
        cursor.execute(query)
        columns = [row[0] for row in cursor.fetchall()]
    else:
        raise ValueError(f'Unsupported database platform: {platform}')
    return columns

def create_extra_field_table(catalog, entity, data_item_type):
        connection = establish_connection2('MySql',catalog)
        cursor = connection.cursor()

        #creating a separate table for company extra_fields
        cursor.execute("SET SESSION group_concat_max_len = 100000;")

        cursor.execute(f"""
            SELECT DISTINCT field_name
            FROM extra_field
            WHERE data_item_type = {data_item_type}
        """)
        field_names = [row[0] for row in cursor.fetchall()]

        column_expressions = []
        for field in field_names:
            sanitized_name = ''.join(c for c in field if c.isalnum() or c.isspace())[:50]
            alias = sanitized_name.strip()
            field = field.replace("'", "''")
            column_expr = f"""GROUP_CONCAT(CASE WHEN f.field_name = '{field}' THEN 
                COALESCE(cf.value_text, efo.value, cf.value_date, cf.value_numeric, cf.value_user_id) 
                END) AS `{alias}`"""
            column_expressions.append(column_expr)

        extrafield_columns = ",\n    ".join(column_expressions)

        extra_field_create_query = f"""
            create table {catalog}centralized.{entity}_extra_fields ROW_FORMAT=DYNAMIC AS
            SELECT cf.data_item_id,{extrafield_columns}
            FROM extra_field_value cf
            JOIN extra_field f ON cf.extra_field_id = f.extra_field_id
            LEFT JOIN extra_field_option efo on efo.extra_field_option_id = cf.value_extra_field_option_id
            where data_item_type = {data_item_type}
            GROUP BY cf.data_item_id
        """

        try:
            cursor.execute(extra_field_create_query)
            connection.commit()
            print("Table created successfully.")
        except mysql.connector.Error as err:
            print("Error:", err)

def create_emails_and_phones_field_table(catalog, entity, data_item_type):
        connection = establish_connection2('MySql',catalog)
        cursor = connection.cursor()
        
        email_and_phone = f"""
            create table {catalog}centralized.{entity}_emails_and_phones as
            with cte as (
                select data_item_id, GROUP_CONCAT(email) non_primary_emails  
                from data_item_email 
                where data_item_type = {data_item_type} and 
                    data_item_email_id not in (select data_item_email_id from data_item_email_primary diep) 
                group by data_item_id 
            ), cte_phone as (
                select data_item_id, `number`, national_number, country_code, extension, type, ROW_NUMBER() over(partition by data_item_id order by  date_created desc) rwn
                from phone 
                where data_item_type = {data_item_type}
            )
            select diep.data_item_id, die.email as `primary_email`, cte.non_primary_emails, `number`,national_number ,country_code, extension
            from {entity} can
                left join data_item_email_primary diep on can.{entity}_id = diep.data_item_id  
                left join data_item_email die on die.data_item_email_id= diep.data_item_email_id 
                left join cte on cte.data_item_id = diep.data_item_id 
                left join cte_phone cp on cp.data_item_id = can.{entity}_id and rwn = 1
        """

        try:
            cursor.execute(email_and_phone)
            connection.commit()
            print("Table created successfully.")
        except mysql.connector.Error as err:
            print("Error:", err)

# Main function
def createcatscentralizeddata(catalog, candidatefilter = "1=1", companyfilter= "1=1",  contactfilter= "1=1", jobfilter= "1=1", assignmentfilter= "1=1", dealfilter= "1=1"):
    print('ANALYSES STARTED:')
    connection = establish_connection2('MySql',catalog)
    connection.autocommit = True 
    cursor = connection.cursor()
    try:
        cursor.execute(f"""
            drop database if exists {catalog}centralized;
        """)
        connection.commit()

        createdatabase = f"""
            CREATE DATABASE IF NOT EXISTS {catalog}centralized;
        """
        cursor.execute(createdatabase)
        connection.commit()

        candidateDisplayNames = f"""
        create table {catalog}centralized.displayCandidateNames
        with displaynames as (SELECT 
            '' columnName ,'' display,'' dateLastModified  , '' rn
            FROM {catalog}.candidate bfm )
            select *  
            from displaynames where 1=0
        """
        cursor.execute(candidateDisplayNames)
        connection.commit()

        companyDisplayNames = f"""
         create table {catalog}centralized.displayCompanyNames
         with displaynames as (SELECT 
            '' columnName ,'' display,'' dateLastModified  , '' rn
            FROM {catalog}.candidate bfm )
            select * 
            from displaynames where 1=0
        """
        cursor.execute(companyDisplayNames)
        connection.commit()


        contactDisplayNames = f"""
        create table {catalog}centralized.displayContactNames
        with displaynames as (SELECT 
            '' columnName ,'' display,'' dateLastModified  , '' rn
            FROM {catalog}.candidate bfm )
            select * 
            from displaynames where 1=0
        """
        cursor.execute(contactDisplayNames)
        connection.commit()
    
        JobDisplayNames = f"""
        create table {catalog}centralized.displayJobNames
        with displaynames as (SELECT 
            '' columnName ,'' display,'' dateLastModified  , '' rn
            FROM {catalog}.candidate bfm )
            select * 
            from displaynames where 1=0
        """
        cursor.execute(JobDisplayNames)
        connection.commit()

        AssignmentDisplayNames = f"""
        create table {catalog}centralized.displayAssignmentNames
        with displaynames as (SELECT 
            '' columnName ,'' display,'' dateLastModified  , '' rn
            FROM {catalog}.candidate bfm )
            select * 
            from displaynames where 1=0
        """
        cursor.execute(AssignmentDisplayNames)
        connection.commit()
        #CANDIDATE   #########################################################################

        # connection = establish_connection2('MySql',catalog)
        # df = pd.read_sql_query(f"""select contactid, fieldid, value from {catalog}.candidatecustomfield where value is not null""", connection)
       
        # df_grouped = df.groupby(['contactid', 'fieldid'])['value'] \
        #        .agg(', '.join).reset_index()

        # # Pivot the result
        # pivoted = df_grouped.pivot(index='contactid', columns='fieldid', values='value').reset_index()
        # print(pivoted)
        # df.to_sql(
        #     name="your_table_name",     # destination table name
        #     con=connection,                 # SQLAlchemy engine
        #     if_exists="replace",        # options: 'fail', 'replace', 'append'
        #     index=False                 # don’t write DataFrame index as a column
        # )


        candidate_metadata = f"""
            CREATE TABLE {catalog}centralized.metaCandidate (
                fieldname varchar(500) COLLATE utf8mb4_unicode_ci NULL,
                displayName varchar(500) COLLATE utf8mb4_unicode_ci NULL,
                RCRMFieldName varchar(500) COLLATE utf8mb4_unicode_ci NULL,
                Remark text COLLATE utf8mb4_unicode_ci NULL,
                maxLength integer NULL,
                data_type varchar(100) COLLATE utf8mb4_unicode_ci NULL
            )
        """

        cursor.execute(candidate_metadata)
        connection.commit()

        #creating a separate table for candidate extra_fields
        create_extra_field_table(catalog, 'candidate', 100)

        #create table for emails and phone fields
        create_emails_and_phones_field_table(catalog, 'candidate', 100)

        candidatet1cols= get_table_columns(cursor, 'candidate','MySql',catalog,'')
        candidatet2cols= get_table_columns(cursor, 'candidate_extra_fields','MySql',catalog+'centralized','')
        candidatet3cols= get_table_columns(cursor, 'candidate_emails_and_phones','MySql',catalog+'centralized','')
        
        # Format column names
        formatted_candidate_columns = [
                f'a.`{col}` as `a.{col}`' for col in candidatet1cols
            ] + [
                f'b.`{col}` as `extra_field.{col}`' for col in candidatet2cols if col not in ('data_item_id')
            ] + [
                col for col in candidatet3cols if col not in ('data_item_id')
            ]
        
        # Convert list to string
        candidate_select_statement = ", ".join(formatted_candidate_columns)
        candidate_data = f"""
            create table {catalog}centralized.candidate
            select {candidate_select_statement}
            from {catalog}.Candidate a
                left join {catalog}centralized.candidate_emails_and_phones c on a.candidate_id = c.data_item_id
                left join {catalog}centralized.candidate_extra_fields b on a.candidate_id = b.data_item_id
                where {candidatefilter}
        """
        
        print(candidate_data)
        cursor.execute(candidate_data)
        connection.commit()

        candidate_metadata_insert(catalog,candidatefilter)
        print('candidate_metadata_insert out')
         # Company #########################################################################
        company_metadata = f"""
            CREATE TABLE {catalog}centralized.metaCompany (
                fieldname varchar(500) COLLATE utf8mb4_unicode_ci NULL,
                displayName varchar(500) COLLATE utf8mb4_unicode_ci NULL,
                RCRMFieldName varchar(500) COLLATE utf8mb4_unicode_ci NULL,
                Remark text COLLATE utf8mb4_unicode_ci NULL,
                maxLength int NULL,
                data_type varchar(100) COLLATE utf8mb4_unicode_ci NULL
            )
        """

        cursor.execute(company_metadata)
        connection.commit()

        #creating a separate table for company extra_fields
        create_extra_field_table(catalog, 'company', 200)

        #create table for emails and phone fields
        create_emails_and_phones_field_table(catalog, 'company', 200)

        company1cols =  get_table_columns(cursor, 'company','MySql',catalog,'')
        company2cols =  get_table_columns(cursor, 'company_extra_fields','MySql',catalog+'centralized','')
        company3cols =  get_table_columns(cursor, 'company_emails_and_phones','MySql',catalog+'centralized','')

        # Format column names
        formatted_company_columns = [
                f'a.`{col}` as `a.{col}`' for col in company1cols
            ] + [
                f'b.`{col}` as `extra_field.{col}`' for col in company2cols if col not in ('data_item_id')
            ] + [
                col for col in company3cols if col not in ('data_item_id')
            ]

        company_select_statement = ", ".join(formatted_company_columns)

        company_data = f"""
            create table {catalog}centralized.company
            select {company_select_statement} 
            from {catalog}.company a
                left join {catalog}centralized.company_emails_and_phones c on a.company_id = c.data_item_id
                left join {catalog}centralized.company_extra_fields b on a.company_id = b.data_item_id
        """

        # print(company_data)
        cursor.execute(company_data)
        connection.commit()

        company_metadata_insert(catalog,companyfilter)

        # Contact    #########################################################################

        contact_metadata = f"""
            CREATE TABLE {catalog}centralized.metaContact (
                fieldname varchar(500) COLLATE utf8mb4_unicode_ci NULL,
                displayName varchar(500) COLLATE utf8mb4_unicode_ci NULL,
                RCRMFieldName varchar(500) COLLATE utf8mb4_unicode_ci NULL,
                Remark text COLLATE utf8mb4_unicode_ci NULL,
                maxLength int NULL,
                data_type varchar(100) COLLATE utf8mb4_unicode_ci NULL
            )
        """

        cursor.execute(contact_metadata)
        connection.commit()

        #creating a separate table for company extra_fields
        create_extra_field_table(catalog, 'contact', 300)

        #create table for emails and phone fields
        create_emails_and_phones_field_table(catalog, 'contact', 300)

        contactt1cols= get_table_columns(cursor, 'contact','MySql',catalog,'')
        contactt2cols= get_table_columns(cursor, 'contact_extra_fields','MySql',catalog+'centralized','')
        contactt3cols= get_table_columns(cursor, 'contact_emails_and_phones','MySql',catalog+'centralized','')

        # Format column names
        formatted_contact_columns = [
                f'a.`{col}` as `a.{col}`' for col in contactt1cols
            ] + [
                f'b.`{col}` as `extra_field.{col}`' for col in contactt2cols if col not in ('data_item_id')
            ] + [
                col for col in contactt3cols if col not in ('data_item_id')
            ]

        # Convert list to string
        contact_select_statement = ", ".join(formatted_contact_columns)

        contact_data = f"""
            create table {catalog}centralized.contact
            select {contact_select_statement} 
            from {catalog}.contact a
                left join {catalog}centralized.contact_emails_and_phones c on a.contact_id = c.data_item_id
                left join {catalog}centralized.contact_extra_fields b on a.contact_id = b.data_item_id
            """

        cursor.execute(contact_data)
        connection.commit()

        contact_metadata_insert(catalog,contactfilter)

        # JOB    #########################################################################

        job_metadata = f"""
            CREATE TABLE {catalog}centralized.metaJob (
                fieldname varchar(500) COLLATE utf8mb4_unicode_ci NULL,
                displayName varchar(500) COLLATE utf8mb4_unicode_ci NULL,
                RCRMFieldName varchar(500) COLLATE utf8mb4_unicode_ci NULL,
                Remark text COLLATE utf8mb4_unicode_ci NULL,
                maxLength int NULL,
                data_type varchar(100) COLLATE utf8mb4_unicode_ci NULL
            )
        """

        cursor.execute(job_metadata)
        connection.commit()        

        create_extra_field_table(catalog, 'job', 400)

        job1cols= get_table_columns(cursor, 'joborder','MySql',catalog,'')
        job2cols= get_table_columns(cursor, 'job_extra_fields','MySql',catalog+'centralized','')

       # Format column names
        formatted_job_columns = [
                f'a.`{col}` as `a.{col}`' for col in job1cols
            ] + [
                f'b.`{col}` as `extra_field.{col}`' for col in job2cols if col not in ('data_item_id')
            ]

        job_select_statement = ", ".join(formatted_job_columns)

        job_data = f"""
            create table {catalog}centralized.job
            select {job_select_statement} 
            from {catalog}.joborder a
                left join {catalog}centralized.job_extra_fields b on a.joborder_id = b.data_item_id
            """

        # print(job_data)
        cursor.execute(job_data)
        connection.commit()

        job_metadata_insert(catalog,jobfilter)

        #Assignment  #########################################################################
        assignment_metadata = f"""
            CREATE TABLE {catalog}centralized.metaAssignment (
                fieldname varchar(500) COLLATE utf8mb4_unicode_ci NULL,
                displayName varchar(500) COLLATE utf8mb4_unicode_ci NULL,
                RCRMFieldName varchar(500) COLLATE utf8mb4_unicode_ci NULL,
                Remark text COLLATE utf8mb4_unicode_ci NULL,
                maxLength int NULL,
                data_type varchar(100) COLLATE utf8mb4_unicode_ci NULL
            )
        """

        cursor.execute(assignment_metadata)
        connection.commit()        

        assignment1cols= get_table_columns(cursor, 'workflow_pipeline','MySql',catalog,'')
        assignment2cols= get_table_columns(cursor, 'workflow_item','MySql',catalog,'')
        assignment3cols= get_table_columns(cursor, 'workflow_status','MySql',catalog,'')

        # Identify duplicates
        duplicates = (set(assignment1cols) & set(assignment2cols))|(set(assignment1cols) & set(assignment3cols))|(set(assignment3cols) & set(assignment2cols))
        
        # Format column names
        formatted_assignment_columns = [
            f'a.{col} as "a.{col}"' if col in duplicates else col for col in assignment1cols
        ] + [
            col for col in assignment2cols if col not in duplicates
        ]

        assignment_select_statement = ", ".join(formatted_assignment_columns)

        assignment_data = f"""
            create table {catalog}centralized.assignment
            select {assignment_select_statement + ',title'} 
            from {catalog}.workflow_pipeline a 
            inner join workflow_item b on a.workflow_pipeline_id = b.data_item_id and b.data_item_type = 800 and b.is_current = 1
            left join workflow_status c on c.workflow_status_id = b.workflow_status_id 
             """

        # print('assignment stmnt:')
        # print(assignment_data)
        cursor.execute(assignment_data)
        connection.commit()

        assignment_metadata_insert(catalog,assignmentfilter)


        #Note  #########################################################################
        note_metadata = f"""
            CREATE TABLE {catalog}centralized.metaNote (
                fieldname varchar(500) COLLATE utf8mb4_unicode_ci NULL,
                displayName varchar(500) COLLATE utf8mb4_unicode_ci NULL,
                RCRMFieldName varchar(500) COLLATE utf8mb4_unicode_ci NULL,
                Remark text COLLATE utf8mb4_unicode_ci NULL,
                maxLength int NULL,
                data_type varchar(100) COLLATE utf8mb4_unicode_ci NULL
            )
        """

        cursor.execute(note_metadata)
        connection.commit()        

        note1cols= get_table_columns(cursor, 'activity_note','MySql',catalog,'')
        note2cols= get_table_columns(cursor, 'activity','MySql',catalog,'')

        # Identify duplicates
        duplicates = set(note1cols) & set(note2cols)
        
        # Format column names
        formatted_note_columns = [
            f'a.{col} as "a.{col}"' if col in duplicates else col for col in note1cols
        ] + [
            col for col in note2cols if col not in duplicates
        ]

        note_select_statement = ", ".join(formatted_note_columns)   

        note_data = f"""
            create table {catalog}centralized.note     
            select {note_select_statement} 
            from {catalog}.activity_note a
                inner join activity b on a.activity_id = b.activity_id 
                left join activity_type c on c.activity_type_id = b.`type`
            """

        cursor.execute(note_data)
        connection.commit()

        note_metadata_insert(catalog)
    except Error as e:
        print(f"Error: {e}")

    finally:
        # if connection.is_connected():
        cursor.close()
        connection.close()