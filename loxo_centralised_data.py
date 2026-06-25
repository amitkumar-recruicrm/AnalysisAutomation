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
                (SELECT COUNT(DISTINCT people_id) 
                FROM people_phones a
                    inner join people b on a.people_id = b.id
                WHERE b.phone NOT REGEXP '[0-9]+'),
                ' records have invalid data. We will skip these.
                ',
                (SELECT COUNT(*) 
                FROM (
                    SELECT people_id, ROW_NUMBER() OVER(PARTITION BY people_id ORDER BY phone DESC) rwn
                    FROM people_phones
                    inner join people b on a.people_id = b.id
                    WHERE b.phone IS NOT NULL
                ) AS sub
                WHERE rwn = 2),
                ' candidates have multiple phone numbers. Should we keep 1 phone number in native phone field and another in a custom field? Please specify.'
            ),
            '0',
            '';
    """

    # cursor.execute(phone)
    # connection.commit()
 
    somebasicdetails = f"""
    insert into {catalog}centralized.metaCandidate
    select 'a.id', 'a.id','','Used for migration internally.','0',''
    UNION
    select 'a.name','a.name','name',
            'We will keep first word as first name and rest of the text as last name.',
            (select max(char_length(`a.name`)) FROM {catalog}centralized.candidate)
            ,'text'
    UNION
    select 'a.ownedBy', 'a.ownedBy','ownerid','Please mention a default owner.','0',''
    UNION
    select 'a.createdBy', 'a.createdBy','createdBy','','0',''
    UNION
    select 'a.updatedBy', 'a.updatedBy','updatedby','','0',''
    UNION
    select 'a.created', 'a.created','createdon','','0',''
    UNION
    select 'a.updated', 'a.updated','updatedon','','0',''
    UNION
    select 'a.pic', 'a.pic','profile_pic','','0',''
    UNION
    select 'a.willing_to_relocate', 'a.willing_to_relocate','willingtorelocate','','0',''
    UNION
    select 'a.resumes', 'a.resumes','resume','We will keep most recent uploaded resume in resume section and rest of the file in file section.','0',''
    """

    cursor.execute(somebasicdetails)
    connection.commit()

    
def company_metadata_insert(catalog,companyfilter):
    connection = establish_connection2('MySql',catalog)
    cursor = connection.cursor()

    somebasicdetails = f"""
    insert into {catalog}centralized.metaCompany
    select 'a.id','id','','Used for migration internally.','0',''
    union
    select 'a.name','name','companyname','','0',''
    UNION
    select 'a.ownedBy', 'a.ownedBy','ownerid','Please mention a default owner.','0',''
    UNION
    select 'a.createdBy', 'a.createdBy','createdBy','','0',''
    UNION
    select 'a.updatedBy', 'a.updatedBy','updatedby','','0',''
    UNION
    select 'a.created', 'a.created','createdon','','0',''
    UNION
    select 'a.updated', 'a.updated','updatedon','','0',''
    UNION
    select 'a.url', 'a.url','website/ sanitized_website','','0',''
    UNION
    select 'a.documents', 'a.documents','File section','All valid documents will be migrated to file section.','0',''
    UNION
    select 'a.logo', 'a.logo','company logo','All valid logo images will be migrated as company logos','0',''
    """

    cursor.execute(somebasicdetails)
    connection.commit()


def contact_metadata_insert(catalog,contactfilter):	
    connection = establish_connection2('MySql',catalog)
    cursor = connection.cursor()

    somebasicdetails = f"""
    insert into {catalog}centralized.metaContact
    select 'a.candidate_id', 'a.candidate_id','','Used for migration internally.','0',''
    UNION
    select 'a.name','a.name','name',
            '',
            (select max(char_length(`a.name`)) FROM {catalog}centralized.candidate)
            ,'text'
    UNION
    select 'a.ownedBy', 'a.ownedBy','ownerid','Please mention a default owner.','0',''
    UNION
    select 'a.createdBy', 'a.createdBy','createdBy','','0',''
    UNION
    select 'a.updatedBy', 'a.updatedBy','updatedby','','0',''
    UNION
    select 'a.created', 'a.created','createdon','','0',''
    UNION
    select 'a.updated', 'a.updated','updatedon','','0',''
    """

    cursor.execute(somebasicdetails)
    connection.commit()

def job_metadata_insert(catalog,jobfilter):	
    connection = establish_connection2('MySql',catalog)
    cursor = connection.cursor()


    somebasicdetails = f"""
    insert into {catalog}centralized.metaJob
    select 'a.id','id','','Used for migration.','0',''
    UNION
    select 'a.contacts','contacts','','Required to map job with contact.','0',''
    UNION
    select 'a.company','company','','Required to map job with company.','0',''
    UNION
    select 'a.title','title','job_title','',(SELECT MAX(CHAR_LENGTH(`a.title`)) from {catalog}centralized.job),'' 
    UNION
    select 'a.number_of_openings','number_of_openings','noofopenings','',(SELECT MAX(CHAR_LENGTH(`a.number_of_openings`)) from {catalog}centralized.job),''
    UNION
    select 'a.ownedBy', 'a.ownedBy','ownerid','Please mention a default owner.','0',''
    UNION
    select 'a.createdBy', 'a.createdBy','createdBy','','0',''
    UNION
    select 'a.updatedBy', 'a.updatedBy','updatedby','','0',''
    UNION
    select 'a.created', 'a.created','createdon','','0',''
    UNION
    select 'a.updated', 'a.updated','updatedon','','0',''
    """

    cursor.execute(somebasicdetails)
    connection.commit()


def assignment_metadata_insert(catalog,assignmentfilter):	
    connection = establish_connection2('MySql',catalog)
    cursor = connection.cursor()

    somebasicdetails = f"""
    insert into {catalog}centralized.metaAssignment
    select 'a.joborder_id','a.joborder_id','Job','Required to map assignment with job.','0',''
    UNION
    select 'a.candidate_id','a.candidate_id','Candidate','Required to map assignment with Candidate.','0',''
    UNION
    select 'a.added_by', 'a.added_by','ownerid, createdby, updatedby','Please mention default owner.','0','' 
    UNION 
    select 'a.Date_Created','Date_Created','createdon','','0',''
    UNION
    select 'a.date_modified','date_modified','updatedon, stagedate','Will keep createdon date as updatedon when it is empty.','0','date'
   """

    cursor.execute(somebasicdetails)
    connection.commit()

def note_metadata_insert(catalog):	
    connection = establish_connection2('MySql',catalog)
    cursor = connection.cursor()

    somebasicdetails = f"""
    insert into {catalog}centralized.metaNote
    select 'person','person','candidate, contact','Required to map note with entities.','0',''
    UNION
    select 'job','job','job','Required to map note with job.','0',''
    UNION
    select 'notes', 'notes','description','A note in RCRM have a UI limit of 10000 characters.',(SELECT MAX(CHAR_LENGTH(notes)) from {catalog}centralized.note),''
    UNION
    select 'type', 'type','notetype','Please provide mapping in note type mapping sheet.','0',''   
    UNION
    select 'a.createdBy', 'a.createdBy','createdBy','','0',''
    UNION
    select 'a.updatedBy', 'a.updatedBy','updatedby','','0',''
    UNION
    select 'a.created', 'a.date_created','createdon','','0',''
    UNION
    select 'a.updated', 'a.date_modified','updatedon','','0',''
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


# Main function
def createloxocentralizeddata(catalog, candidatefilter = "1=1", companyfilter= "1=1",  contactfilter= "1=1", jobfilter= "1=1", assignmentfilter= "1=1", dealfilter= "1=1"):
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
            FROM {catalog}.people bfm )
            select *  
            from displaynames where 1=0
        """
        cursor.execute(candidateDisplayNames)
        connection.commit()

        companyDisplayNames = f"""
         create table {catalog}centralized.displayCompanyNames
         with displaynames as (SELECT 
            '' columnName ,'' display,'' dateLastModified  , '' rn
            FROM {catalog}.companies bfm )
            select * 
            from displaynames where 1=0
        """
        cursor.execute(companyDisplayNames)
        connection.commit()


        contactDisplayNames = f"""
        create table {catalog}centralized.displayContactNames
        with displaynames as (SELECT 
            '' columnName ,'' display,'' dateLastModified  , '' rn
            FROM {catalog}.people bfm )
            select * 
            from displaynames where 1=0
        """
        cursor.execute(contactDisplayNames)
        connection.commit()
    
        JobDisplayNames = f"""
        create table {catalog}centralized.displayJobNames
        with displaynames as (SELECT 
            '' columnName ,'' display,'' dateLastModified  , '' rn
            FROM {catalog}.jobs bfm )
            select * 
            from displaynames where 1=0
        """
        cursor.execute(JobDisplayNames)
        connection.commit()

        AssignmentDisplayNames = f"""
        create table {catalog}centralized.displayAssignmentNames
        with displaynames as (SELECT 
            '' columnName ,'' display,'' dateLastModified  , '' rn
            FROM {catalog}.jobs_candidates bfm )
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

        candidatet1cols= get_table_columns(cursor, 'people','MySql',catalog,'')
        
        # Format column names
        formatted_candidate_columns = [
                f'a.`{col}` as `a.{col}`' for col in candidatet1cols
            ]
        
        # Convert list to string
        candidate_select_statement = ", ".join(formatted_candidate_columns)
        candidate_data = f"""
            create table {catalog}centralized.candidate
            select {candidate_select_statement}
            from {catalog}.people a
                where {candidatefilter}
        """
        
        # print(candidate_data)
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

        company1cols =  get_table_columns(cursor, 'companies','MySql',catalog,'')
        print('companies - ')
        # Format column names
        formatted_company_columns = [
                f'a.`{col}` as `a.{col}`' for col in company1cols
            ]

        company_select_statement = ", ".join(formatted_company_columns)

        company_data = f"""
            create table {catalog}centralized.company
            select {company_select_statement} 
            from {catalog}.companies a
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

        contactt1cols= get_table_columns(cursor, 'people','MySql',catalog,'')

        # Format column names
        formatted_contact_columns = [
                f'a.`{col}` as `a.{col}`' for col in contactt1cols
            ]

        # Convert list to string
        contact_select_statement = ", ".join(formatted_contact_columns)

        contact_data = f"""
            create table {catalog}centralized.contact
            select {contact_select_statement} 
            from {catalog}.people a
            where {contactfilter}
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

        job1cols= get_table_columns(cursor, 'jobs','MySql',catalog,'')

       # Format column names
        formatted_job_columns = [
                f'a.`{col}` as `a.{col}`' for col in job1cols
            ]

        job_select_statement = ", ".join(formatted_job_columns)

        job_data = f"""
            create table {catalog}centralized.job
            select {job_select_statement} 
            from {catalog}.jobs a
            where {jobfilter}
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

        assignment1cols= get_table_columns(cursor, 'jobs_candidates','MySql',catalog,'')

        # Format column names
        formatted_assignment_columns = [
            f'a.{col} as "a.{col}"' for col in assignment1cols
        ]

        assignment_select_statement = ", ".join(formatted_assignment_columns)

        assignment_data = f"""
            create table {catalog}centralized.assignment
            select {assignment_select_statement} 
            from {catalog}.jobs_candidates a 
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

        note1cols= get_table_columns(cursor, 'activities','MySql',catalog,'')
        
        print(note1cols)


        # Format column names
        formatted_note_columns = [
            f'a.{col} as "a.{col}"' for col in note1cols
        ]

        note_select_statement = ", ".join(formatted_note_columns)   

        note_data = f"""
            create table {catalog}centralized.note     
            select {note_select_statement} 
            from {catalog}.activities a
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