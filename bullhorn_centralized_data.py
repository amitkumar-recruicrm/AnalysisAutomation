import os
from dotenv import load_dotenv
import re
import pyodbc
import mysql.connector
import psycopg2
from mysql.connector import Error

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


# def createzohocentralizeddata():


def candidate_metadata_insert(catalog,candidatefilter):
    connection = establish_connection2('SqlServer',catalog)
    cursor = connection.cursor()

    # SQL query with SET instead of direct assignment
    phone = f"""
            DECLARE @mobile_count INT, @phone_count INT;

            SELECT @mobile_count = COUNT(*) FROM {catalog}centralized.dbo.candidate WHERE mobile IS NOT NULL;

            SELECT @phone_count = COUNT(*) FROM {catalog}centralized.dbo.candidate WHERE phone IS NOT NULL;

            IF @mobile_count > @phone_count
            BEGIN
                ;WITH cte AS (
                    SELECT DISTINCT CONCAT(mobile, CHAR(10)) AS mobile
                    FROM {catalog}centralized.dbo.candidate
                    WHERE mobile NOT LIKE '%[0-9]%' AND mobile !=''
                )
                INSERT INTO {catalog}centralized.dbo.metaCandidate
                SELECT 
                    'mobile' AS source_field,
                    'mobile' AS source_value,
                    'contactnumber' AS category,
                    CONCAT(
                        (SELECT COUNT(*) FROM {catalog}centralized.dbo.candidate WHERE mobile != ''),
                        ' records have data. ',
                        (SELECT COUNT(*) FROM {catalog}centralized.dbo.candidate WHERE mobile NOT LIKE '%[0-9]%' and mobile!=''),
                        ' records have invalid mobile numbers. Skipping example: ',
                        COALESCE((SELECT mobile FROM cte ORDER BY mobile DESC OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY), ''),
                        COALESCE((SELECT mobile FROM cte ORDER BY mobile OFFSET 1 ROWS FETCH NEXT 1 ROWS ONLY), ''),
                        COALESCE((SELECT mobile FROM cte ORDER BY mobile DESC OFFSET 2 ROWS FETCH NEXT 1 ROWS ONLY), ''),
                        COALESCE((SELECT mobile FROM cte ORDER BY mobile OFFSET 3 ROWS FETCH NEXT 1 ROWS ONLY), '')
                    ) AS details,
                    (SELECT MAX(LEN(mobile)) FROM {catalog}centralized.dbo.candidate) AS max_length,
                    'text' AS data_type;
            END
            ELSE
            BEGIN
                ;WITH cte AS (
                    SELECT DISTINCT CONCAT(phone, CHAR(10)) AS phone
                    FROM {catalog}centralized.dbo.candidate
                    WHERE phone NOT LIKE '%[0-9]%' AND phone!=''
                )
                INSERT INTO {catalog}centralized.dbo.metaCandidate
                SELECT 
                    'phone',
                    'phone',
                    'contactnumber',
                    CONCAT(
                        (SELECT COUNT(*) FROM {catalog}centralized.dbo.candidate WHERE phone != ''),
                        ' records have data. ',
                        (SELECT COUNT(*) FROM {catalog}centralized.dbo.candidate WHERE phone NOT LIKE '%[0-9]%' and phone!=''),
                        ' records have invalid phone numbers. Skipping example: ',
                        COALESCE((SELECT phone FROM cte ORDER BY phone DESC OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY), ''),
                        COALESCE((SELECT phone FROM cte ORDER BY phone OFFSET 1 ROWS FETCH NEXT 1 ROWS ONLY), ''),
                        COALESCE((SELECT phone FROM cte ORDER BY phone DESC OFFSET 2 ROWS FETCH NEXT 1 ROWS ONLY), ''),
                        COALESCE((SELECT phone FROM cte ORDER BY phone OFFSET 3 ROWS FETCH NEXT 1 ROWS ONLY), '')
                    ),
                    (SELECT MAX(LEN(phone)) FROM {catalog}centralized.dbo.candidate),
                    'text';
            END;
    """
    # Execute the query
    cursor.execute(phone)
    connection.commit()

    emailid = f"""
        with cte as (SELECT distinct CONCAT(email, CHAR(10)) as email
        FROM {catalog}centralized.dbo.candidate
        WHERE email NOT LIKE '%@%.%' and len(email)>4)
        insert into {catalog}centralized.dbo.metaCandidate
        select 'email','email','emailid',
            concat(
            (select count(*) FROM {catalog}centralized.dbo.candidate
            where email!=''
            ),
            ' records have data. ',
            (select count(*) FROM {catalog}centralized.dbo.candidate
            where email not like '%@%.%'
            ),
            ' records have invalid emails will skip 
example:
',
            (select email from cte
            ORDER BY email desc
            OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY
            ),
            (select email from cte
            ORDER BY email 
            OFFSET 1 ROWS FETCH NEXT 1 ROWS ONLY
            ),
            (select email from cte
            ORDER BY email desc
            OFFSET 2 ROWS FETCH NEXT 1 ROWS ONLY
            ),
            (select email from cte
            ORDER BY email 
            OFFSET 3 ROWS FETCH NEXT 1 ROWS ONLY
            )
            ),
            (select max(len(email)) FROM {catalog}centralized.dbo.candidate)
            ,'text'
    """
    cursor.execute(emailid)
    connection.commit()

    comments = f"""
    insert into {catalog}centralized.dbo.metaCandidate
    select 'comments','comments','note',
    concat((select count(*) from {catalog}centralized.dbo.candidate
    where cast(comments as nvarchar(max))!=''
    ),' records have data. Please mention if required.
Example:
',(
    select top(1) substring(comments,1,200) from {catalog}centralized.dbo.candidate
    where cast(comments as nvarchar(max))!='' AND 
    len(cast(comments as nvarchar(max)))>200
    )
    ),
    (select max(len(cast(comments as nvarchar(max)))) from {catalog}centralized.dbo.candidate),
    'text'
    """

    cursor.execute(comments)
    connection.commit()

    somebasicdetails = f"""
    insert into {catalog}centralized.dbo.metaCandidate
    select 'firstName','firstName','firstname',
            concat(
            (select count(*) FROM {catalog}centralized.dbo.candidate
            where (firstName='' or firstName is null) and (lastName='' or lastName is null)),
            ' records have blank first and last name. Please mention default name if required.'
            ),
            (select max(len(firstName)) FROM {catalog}centralized.dbo.candidate)
            ,'text'
    UNION
    select 'lastName','lastName','lastname',
            '',
            (select max(len(lastName)) FROM {catalog}centralized.dbo.candidate)
            ,'text'
    UNION
    select 'recruiterUserID', 'recruiterUserID','ownerid/createdby/updatedby','Please mention default owner.','',''
    UNION
    select 'bc.dateAdded','dateAdded','createdon','','',''
    UNION
    select 'dateLastModified','dateLastModified','updatedon','Will keep createdon as updatedon when it is empty.','','date'
    UNION 
    select 'experience','experience','workexpyr','',(select max(len(experience)) from {catalog}centralized.dbo.candidate),'date'
    UNION 
    select 'salaryLow','salaryLow','currentsalary','',(select max(len(salaryLow)) from {catalog}centralized.dbo.candidate),'int'
    UNION 
    select 'salary','salary','salaryexpectation','',(select max(len(salary)) from {catalog}centralized.dbo.candidate),'int'
    UNION
    select 'occupation','occupation','position','',(select max(len(occupation)) from {catalog}centralized.dbo.candidate),'varchar'
    UNION
    select 'companyName','companyName','lastorganisation','',(select max(len(companyName)) from {catalog}centralized.dbo.candidate),'varchar'
    UNION
    select 'dateOfBirth','dateOfBirth','candidatedob','','','date'
    UNION
    select 'dateAvailable','dateAvailable','availablefrom','','','date'
    UNION
    select 'source','source','source','It is a text field in rcrm. Please mention if custom dropdown required',(select max(len(source)) from {catalog}centralized.dbo.candidate),''
    UNION
    select 'willRelocate','willRelocate','willingtorelocate','','',''
    UNION
    select 'gender','gender','genderid','','',''
    UNION
    select 'middleName','middleName','',CONCAT(
                        (SELECT COUNT(*) FROM {catalog}centralized.dbo.candidate WHERE middleName != ''),
                        ' records have data. Should we concat it with lastname or create custom field?'),'',''
    UNION
    select 'View_UserDelimitedSkills','Skill/View_UserDelimitedSkills','skill',concat(
    'Will keep this in our default skill fields that''s a text field. Please mention if custom field required
Data Example:
',
    (
    select top(1) View_UserDelimitedSkills from {catalog}centralized.dbo.DelimitedSkills
    where len(View_UserDelimitedSkills)>80 and len(View_UserDelimitedSkills)<200)),'',''

    """
    cursor.execute(somebasicdetails)
    connection.commit()

    address = f"""
        with primaryA as (
        SELECT top(1)
        address1 ,address2 ,city ,state ,bc.Country ,zip 
        FROM {catalog}centralized.dbo.candidate
        left join {catalog}centralized.dbo.bh_country bc on bc.CountryId = candidate.countryID
        where address1!='' and address2!='' and city!='' and state!='' and bc.Country!='' and zip!='')
        ,secondaryA as (
        SELECT top(1)
        address1 ,address2 ,city ,state ,bc.Country ,zip 
        FROM {catalog}centralized.dbo.candidate
        left join {catalog}centralized.dbo.bh_country bc on bc.CountryId = candidate.countryID
        order by len(concat(address1 ,address2 ,city ,state ,bc.Country ,zip) ) desc
        )
        ,example as( select top(1) * from (
        SELECT 1 as rn,* from primaryA
        union
        SELECT 2 as rn,* from secondaryA
        ) a order by rn asc
        ),
        remark as (select 
        concat_ws('','We will concat all fields and add in full address field and city,state,country in their respective columns.

Example:
',concat_ws('
',
        concat('Address1: ',address1),
        concat('Address2: ',address2),
        concat('City: ',city),
        concat('State: ',state),
        concat('Country: ',country),
        concat('zip: ',zip),'',
        'We will store it as:',
        concat('Full Address: ',concat_ws(' ,',address1 ,address2 ,city ,state ,Country ,zip)),
        concat('City: ',city),
        concat('State: ',state),
        concat('Country: ',country)
        )) as remark
        from example)
        insert into {catalog}centralized.dbo.metaCandidate
        select 'address1','address1','address/city/state/country',(select remark from remark),'',''
        UNION
        select 'address2','address2','address/city/state/country',(select remark from remark),'',''
        UNION  
        select 'city','city','address/city/state/country',(select remark from remark),'',''
        UNION
        select 'state','state','address/city/state/country',(select remark from remark),'',''
        UNION
        select 'countryID','countryID','address/city/state/country',(select remark from remark),'',''
        UNION
        select 'zip','zip','address/city/state/country',(select remark from remark),'',''
        UNION
        select 'candidateID','candidateID','','Used for migration.','',''
        UNION
        select 'bc.userID','userID','','Used for migration.','',''
    """
    cursor.execute(address)
    connection.commit()



def company_metadata_insert(catalog,companyfilter):
    connection = establish_connection2('SqlServer',catalog)
    cursor = connection.cursor()

    somebasicdetails = f"""
    insert into {catalog}centralized.dbo.metaCompany
    select 'clientCorporationID','clientCorporationID','','Used for migration.','',''
    union
    select 'name','name','companyname','','',''
    union
    select 'companyDescription','companyDescription','About Company',concat((select count(*) from {catalog}centralized.dbo.company where len(cast(companyDescription as nvarchar(max)))>2500),' records have a length greater than 2.5k (this field supports up to 2.5k only). We will keep those in notes as well.'),'',''
    union
    select 'companyURL','companyURL','website','','',''
    union
    select 'parentClientCorporationID','parentClientCorporationID','parentCompany','','',''
    union 
    select 'View_clientCorporationOwner','View_clientCorporationOwner','ownerid/createdby/updatedby','Please mention default owner.','',''
    union
    select 'dateAdded','dateAdded','createdon','','',''
    UNION
    select 'dateLastModified','dateLastModified','updatedon','Will keep createdon as updatedon when it is empty.','','date'
    """

    cursor.execute(somebasicdetails)
    connection.commit()

    companyaddress = f"""
        with primaryA as (
        SELECT top(1)
        address1 ,address2 ,city ,state ,bc.Country ,zip 
        FROM {catalog}centralized.dbo.company
        left join {catalog}centralized.dbo.bh_country bc on bc.CountryId = company.countryID
        where address1!='' and address2!='' and city!='' and state!='' and bc.Country!='' and zip!='')
        ,secondaryA as (
        SELECT top(1)
        address1 ,address2 ,city ,state ,bc.Country ,zip 
        FROM {catalog}centralized.dbo.company
        left join {catalog}centralized.dbo.bh_country bc on bc.CountryId = company.countryID
        order by len(concat(address1 ,address2 ,city ,state ,bc.Country ,zip) ) desc
        )
        ,example as( select top(1) * from (
        SELECT 1 as rn,* from primaryA
        union
        SELECT 2 as rn,* from secondaryA
        ) a order by rn asc
        ),
        remark as (select 
        concat_ws('','We will concat all fields and add in full address field and city,state,country in their respective columns.

Example:
',concat_ws('
',
        concat('Address1: ',address1),
        concat('Address2: ',address2),
        concat('City: ',city),
        concat('State: ',state),
        concat('Country: ',country),
        concat('zip: ',zip),'',
        'We will store it as:',
        concat('Full Address: ',concat_ws(' ,',address1 ,address2 ,city ,state ,Country ,zip)),
        concat('City: ',city),
        concat('State: ',state),
        concat('Country: ',country)
        )) as remark
        from example)
        insert into {catalog}centralized.dbo.metaCompany
        select 'address1','address1','address/city/state/country',(select remark from remark),'',''
        UNION
        select 'address2','address2','address/city/state/country',(select remark from remark),'',''
        UNION  
        select 'city','city','address/city/state/country',(select remark from remark),'',''
        UNION
        select 'state','state','address/city/state/country',(select remark from remark),'',''
        UNION
        select 'countryID','countryID','address/city/state/country',(select remark from remark),'',''
        UNION
        select 'zip','zip','address/city/state/country',(select remark from remark),'',''
    """
    cursor.execute(companyaddress)
    connection.commit()

def contact_metadata_insert(catalog,contactfilter):	
    connection = establish_connection2('SqlServer',catalog)
    cursor = connection.cursor()

     # SQL query with SET instead of direct assignment
    phone = f"""
            DECLARE @mobile_count INT, @phone_count INT;

            SELECT @mobile_count = COUNT(*) FROM {catalog}centralized.dbo.contact WHERE mobile IS NOT NULL;

            SELECT @phone_count = COUNT(*) FROM {catalog}centralized.dbo.contact WHERE phone IS NOT NULL;

            IF @mobile_count > @phone_count
            BEGIN
                ;WITH cte AS (
                    SELECT DISTINCT CONCAT(mobile, CHAR(10)) AS mobile
                    FROM {catalog}centralized.dbo.contact
                    WHERE mobile NOT LIKE '%[0-9]%' AND mobile !=''
                )
                INSERT INTO {catalog}centralized.dbo.metacontact
                SELECT 
                    'mobile' AS source_field,
                    'mobile' AS source_value,
                    'contactnumber' AS category,
                    CONCAT(
                        (SELECT COUNT(*) FROM {catalog}centralized.dbo.contact WHERE mobile != ''),
                        ' records have data. ',
                        (SELECT COUNT(*) FROM {catalog}centralized.dbo.contact WHERE mobile NOT LIKE '%[0-9]%' and mobile!=''),
                        ' records have invalid mobile numbers. Skipping example: ',
                        COALESCE((SELECT mobile FROM cte ORDER BY mobile DESC OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY), ''),
                        COALESCE((SELECT mobile FROM cte ORDER BY mobile OFFSET 1 ROWS FETCH NEXT 1 ROWS ONLY), ''),
                        COALESCE((SELECT mobile FROM cte ORDER BY mobile DESC OFFSET 2 ROWS FETCH NEXT 1 ROWS ONLY), ''),
                        COALESCE((SELECT mobile FROM cte ORDER BY mobile OFFSET 3 ROWS FETCH NEXT 1 ROWS ONLY), '')
                    ) AS details,
                    (SELECT MAX(LEN(mobile)) FROM {catalog}centralized.dbo.contact) AS max_length,
                    'text' AS data_type;
            END
            ELSE
            BEGIN
                ;WITH cte AS (
                    SELECT DISTINCT CONCAT(phone, CHAR(10)) AS phone
                    FROM {catalog}centralized.dbo.contact
                    WHERE phone NOT LIKE '%[0-9]%' AND phone!=''
                )
                INSERT INTO {catalog}centralized.dbo.metacontact
                SELECT 
                    'phone',
                    'phone',
                    'contactnumber',
                    CONCAT(
                        (SELECT COUNT(*) FROM {catalog}centralized.dbo.contact WHERE phone != ''),
                        ' records have data. ',
                        (SELECT COUNT(*) FROM {catalog}centralized.dbo.contact WHERE phone NOT LIKE '%[0-9]%' and phone!=''),
                        ' records have invalid phone numbers. Skipping example: ',
                        COALESCE((SELECT phone FROM cte ORDER BY phone DESC OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY), ''),
                        COALESCE((SELECT phone FROM cte ORDER BY phone OFFSET 1 ROWS FETCH NEXT 1 ROWS ONLY), ''),
                        COALESCE((SELECT phone FROM cte ORDER BY phone DESC OFFSET 2 ROWS FETCH NEXT 1 ROWS ONLY), ''),
                        COALESCE((SELECT phone FROM cte ORDER BY phone OFFSET 3 ROWS FETCH NEXT 1 ROWS ONLY), '')
                    ),
                    (SELECT MAX(LEN(phone)) FROM {catalog}centralized.dbo.contact),
                    'text';
            END;
    """
    # Execute the query
    cursor.execute(phone)
    connection.commit()



    somebasicdetails = f"""
    insert into {catalog}centralized.dbo.metaContact
    select 'clientID','clientID','','Used for migration.','',''
    UNION
    select 'bc.clientCorporationID','clientCorporationID','company','Used for company mapping.','',''
    UNION
    select 'bc.userID','userID','','Used for migration.','',''
	UNION
	select 'firstName','firstName','firstname',
            concat(
            (select count(*) FROM {catalog}centralized.dbo.contact
            where (firstName='' or firstName is null) and (lastName='' or lastName is null)),
            ' records have blank first and last name. Please mention default name if required.'
            ),
            (select max(len(firstName)) FROM {catalog}centralized.dbo.contact)
            ,'text'
    UNION
    select 'lastName','lastName','lastname',
            '',
            (select max(len(lastName)) FROM {catalog}centralized.dbo.contact)
            ,'text'
    UNION
    select 'recruiterUserID', 'recruiterUserID','ownerid/createdby/updatedby','Please mention default owner.','',''
    UNION
    select 'bc.dateAdded','dateAdded','createdon','','',''
    UNION
    select 'dateLastModified','dateLastModified','updatedon','Will keep createdon as updatedon when it is empty.','','date'
    UNION 
    select 'bc.status','status','stage','Please provide mapping in "Contact Stage Mapping" sheet.','','text'
    UNION 
    select 'occupation','occupation','designation','',(select max(len(occupation)) from {catalog}centralized.dbo.contact),'varchar'
    UNION
    select 'middleName','middleName','',CONCAT(
                        (SELECT COUNT(*) FROM {catalog}centralized.dbo.contact WHERE middleName != ''),
                        ' records have data. Should we concat it with lastname or create custom field?'),'',''
    """

    cursor.execute(somebasicdetails)
    connection.commit()

    address = f"""
        with primaryA as (
        SELECT top(1)
        address1 ,address2 ,city ,state ,bc.Country ,zip 
        FROM {catalog}centralized.dbo.contact
        left join {catalog}centralized.dbo.bh_country bc on bc.CountryId = contact.countryID
        where address1!='' and address2!='' and city!='' and state!='' and bc.Country!='' and zip!='')
        ,secondaryA as (
        SELECT top(1)
        address1 ,address2 ,city ,state ,bc.Country ,zip 
        FROM {catalog}centralized.dbo.contact
        left join {catalog}centralized.dbo.bh_country bc on bc.CountryId = contact.countryID
        order by len(concat(address1 ,address2 ,city ,state ,bc.Country ,zip) ) desc
        )
        ,example as( select top(1) * from (
        SELECT 1 as rn,* from primaryA
        union
        SELECT 2 as rn,* from secondaryA
        ) a order by rn asc
        ),
        remark as (select 
        concat_ws('','We will concat all fields and add in full address field and city,state,country in their respective columns.

Example:
',concat_ws('
',
        concat('Address1: ',address1),
        concat('Address2: ',address2),
        concat('City: ',city),
        concat('State: ',state),
        concat('Country: ',country),
        concat('zip: ',zip),'',
        'We will store it as:',
        concat('Full Address: ',concat_ws(' ,',address1 ,address2 ,city ,state ,Country ,zip)),
        concat('City: ',city),
        concat('State: ',state),
        concat('Country: ',country)
        )) as remark
        from example)
        insert into {catalog}centralized.dbo.metaContact
        select 'address1','address1','address/city/state/country',(select remark from remark),'',''
        UNION
        select 'address2','address2','address/city/state/country',(select remark from remark),'',''
        UNION  
        select 'city','city','address/city/state/country',(select remark from remark),'',''
        UNION
        select 'state','state','address/city/state/country',(select remark from remark),'',''
        UNION
        select 'countryID','countryID','address/city/state/country',(select remark from remark),'',''
        UNION
        select 'zip','zip','address/city/state/country',(select remark from remark),'',''
        """
    cursor.execute(address)
    connection.commit()

    emailid = f"""
        with cte as (SELECT distinct CONCAT(email, CHAR(10)) as email
        FROM {catalog}centralized.dbo.contact
        WHERE email NOT LIKE '%@%.%' and len(email)>4)
        insert into {catalog}centralized.dbo.metaContact
        select 'email','email','emailid',
            concat(
            (select count(*) FROM {catalog}centralized.dbo.contact
            where email!=''
            ),
            ' records have data. ',
            (select count(*) FROM {catalog}centralized.dbo.contact
            where email not like '%@%.%'
            ),
            ' records have invalid emails will skip 
example:
',
            (select email from cte
            ORDER BY email desc
            OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY
            ),
            (select email from cte
            ORDER BY email 
            OFFSET 1 ROWS FETCH NEXT 1 ROWS ONLY
            ),
            (select email from cte
            ORDER BY email desc
            OFFSET 2 ROWS FETCH NEXT 1 ROWS ONLY
            ),
            (select email from cte
            ORDER BY email 
            OFFSET 3 ROWS FETCH NEXT 1 ROWS ONLY
            )
            ),
            (select max(len(email)) FROM {catalog}centralized.dbo.contact)
            ,'text'
    """
    cursor.execute(emailid)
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
def createbullhorncentralizeddata(catalog, candidatefilter, companyfilter,  contactfilter):
    connection = establish_connection2('SqlServer',catalog)
    connection.autocommit = True 
    cursor = connection.cursor()
    try:
        cursor.execute(f"""
        IF EXISTS (SELECT * FROM sys.databases WHERE name = '{catalog}centralized')
        BEGIN
            drop database {catalog}centralized;
        END
        """)
        connection.commit()

        createdatabase = f"""
        IF NOT EXISTS (SELECT * FROM sys.databases WHERE name = '{catalog}centralized')
        BEGIN
            CREATE DATABASE {catalog}centralized;
        END
        """
        cursor.execute(createdatabase)
        connection.commit()


        extraUserData = f"""
        select userID,string_agg(BusinessSectors,';') as View_UserDelimitedBusinessSectors
        into {catalog}centralized.dbo.BusinessSectors
        from {catalog}.bullhorn1.View_UserDelimitedBusinessSectors
        group by userID

        select userID,string_agg(Categories,';') as View_UserDelimitedCategories
        into {catalog}centralized.dbo.DelimitedCategories
        from {catalog}.bullhorn1.View_UserDelimitedCategories
        GROUP BY userID

        select userID,string_agg(Certifications,';') as View_UserDelimitedCertifications
        into {catalog}centralized.dbo.DelimitedCertifications
        from {catalog}.bullhorn1.View_UserDelimitedCertifications
        GROUP BY userID 

        select userID,string_agg(Departments,';') as View_UserDelimitedDepartments
        into {catalog}centralized.dbo.DelimitedDepartments
        from {catalog}.bullhorn1.View_UserDelimitedDepartments
        GROUP BY userID 

        select userID,string_agg(Skills,';') as View_UserDelimitedSkills
        into {catalog}centralized.dbo.DelimitedSkills
        from {catalog}.bullhorn1.View_UserDelimitedSkills
        GROUP BY userID

        select userID,string_agg(Specialties,';') as View_UserDelimitedSpecialties
        into {catalog}centralized.dbo.DelimitedSpecialties
        from {catalog}.bullhorn1.View_UserDelimitedSpecialties
        GROUP BY userID 

        select clientCorporationID,string_agg(ownerID ,';') as View_clientCorporationOwner 
        into {catalog}centralized.dbo.clientCorporationOwner
        from {catalog}.Bullhorn1.View_clientCorporationOwner
        GROUP BY clientCorporationID
        """

        cursor.execute(extraUserData)
        connection.commit()

        candidatet1cols= get_table_columns(cursor, 'BH_Candidate','SqlServer',catalog,'bullhorn1')
        candidatet2cols= get_table_columns(cursor, 'BH_UserContact','SqlServer',catalog,'bullhorn1')
        candidatet3cols= get_table_columns(cursor, 'BH_UserAdditionalCustomFields','SqlServer',catalog,'bullhorn1')

        # Identify duplicates
        duplicates = set(candidatet1cols) & set(candidatet2cols)

        # Format column names
        formatted_candidate_columns = [
            f'bc.{col} as "bc.{col}"' if col in duplicates else col for col in candidatet1cols
        ] + [
            col for col in candidatet2cols if col not in duplicates
        ] + [
            col for col in candidatet3cols if col not in ('userID')
        ]

        # Convert list to string
        candidate_select_statement = ", ".join(formatted_candidate_columns)

        candidate_data = f"""
            select {candidate_select_statement} , View_UserDelimitedBusinessSectors, View_UserDelimitedCategories, View_UserDelimitedCertifications, View_UserDelimitedDepartments, View_UserDelimitedSkills, View_UserDelimitedSpecialties
            into {catalog}centralized.dbo.candidate
            from {catalog}.bullhorn1.BH_Candidate bc 
            inner join {catalog}.bullhorn1.BH_UserContact buc on buc.userID=bc.userID 
            left join {catalog}.bullhorn1.BH_UserAdditionalCustomFields uacf on uacf.userID=bc.userID
            left join {catalog}centralized.dbo.BusinessSectors on BusinessSectors.userID=bc.userID
            left join {catalog}centralized.dbo.DelimitedCategories on DelimitedCategories.userID=bc.userID
            left join {catalog}centralized.dbo.DelimitedCertifications on DelimitedCertifications.userID=bc.userID
            left join {catalog}centralized.dbo.DelimitedDepartments on DelimitedDepartments.userID=bc.userID
            left join {catalog}centralized.dbo.DelimitedSkills on DelimitedSkills.userID=bc.userID
            left join {catalog}centralized.dbo.DelimitedSpecialties on DelimitedSpecialties.userID=bc.userID
            where isPrimaryOwner=1 and bc.isDeleted!=1 and {candidatefilter}
        """

        cursor.execute(candidate_data)
        connection.commit()

        candidateDisplayNames = f"""
        with displaynames as (SELECT 
            columnName ,display, dateLastModified  ,ROW_NUMBER() over(PARTITION By columnName order by isHidden,dateLastModified desc) as rn
            FROM {catalog}.bullhorn1.BH_FieldMap bfm 
            where entity like 'candidate'  and columnName like 'custom%'
            and LOWER(columnName) !=lower(replace(display,' ','')))
            select * 
            into {catalog}centralized.dbo.displayCandidateNames
            from displaynames where rn=1
        """
        cursor.execute(candidateDisplayNames)
        connection.commit()


        companyDisplayNames = f"""
        with displaynames as (SELECT 
            columnName ,display, dateLastModified  ,ROW_NUMBER() over(PARTITION By columnName order by isHidden,dateLastModified desc) as rn
            FROM {catalog}.bullhorn1.BH_FieldMap bfm 
            where entity in ('Client','Client II','Client III','Client IV','Client V') and columnName like 'custom%'
            and LOWER(columnName) !=lower(replace(display,' ','')))
            select * 
            into {catalog}centralized.dbo.displayCompanyNames
            from displaynames where rn=1
        """
        cursor.execute(companyDisplayNames)
        connection.commit()


        contactDisplayNames = f"""
        with displaynames as (SELECT 
            columnName ,display, dateLastModified  ,ROW_NUMBER() over(PARTITION By columnName order by isHidden,dateLastModified desc) as rn
            FROM {catalog}.bullhorn1.BH_FieldMap bfm 
            where entity in ('Client Contact','Client Contact II','Client Contact III','Client Contact IV','Client Contact V') and columnName like 'custom%'
            and LOWER(columnName) !=lower(replace(display,' ','')))
            select * 
            into {catalog}centralized.dbo.displayContactNames
            from displaynames where rn=1
        """
        cursor.execute(contactDisplayNames)
        connection.commit()
    
        candidate_metadata = f"""
            CREATE TABLE {catalog}centralized.dbo.metaCandidate (
                fieldname varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                displayName varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                RCRMFieldName varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                Remark text COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                maxLength int NULL,
                data_type varchar(100) COLLATE SQL_Latin1_General_CP1_CI_AS NULL
            )
        """

        cursor.execute(candidate_metadata)
        connection.commit()

        country_create = f"""
            CREATE TABLE {catalog}centralized.dbo.bh_country (
                Country varchar(250),
                CountryId int NULL
            )
        """

        cursor.execute(country_create)
        connection.commit()


        country_insert = f"""
            INSERT INTO {catalog}centralized.dbo.bh_country (Country,CountryId) VALUES
                (N'Afghanistan',2185),
                (N'Åland Islands',2407),
                (N'Albania',2186),
                (N'Algeria',2187),
                (N'American Samoa',2408),
                (N'Andorra',2188),
                (N'Angola',2189),
                (N'Anguilla',2409),
                (N'Antarctica',2190),
                (N'Antigua and Barbuda',2191),
                (N'Argentina',2192),
                (N'Armenia',2193),
                (N'Aruba',2373),
                (N'Australia',2194),
                (N'Austria',2195),
                (N'Azerbaijan',2196),
                (N'Bahamas',2197),
                (N'Bahrain',2198),
                (N'Bangladesh',2199),
                (N'Barbados',2200),
                (N'Belarus',2201),
                (N'Belgium',2202),
                (N'Belize',2203),
                (N'Benin',2204),
                (N'Bermuda',2372),
                (N'Bhutan',2205),
                (N'Bolivia; Plurinational State',2206),
                (N'Bosnia and Herzegovina',2207),
                (N'Botswana',2208),
                (N'Bouvet Island',2410),
                (N'Brazil',2209),
                (N'British Indian Ocean Territory',2411),
                (N'Brunei Darussalam',2210),
                (N'Bulgaria',2211),
                (N'Burkina Faso',2212),
                (N'Burma',2385),
                (N'Burundi',2213),
                (N'Cambodia',2214),
                (N'Cameroon',2215),
                (N'Canada',2216),
                (N'Cape Verde',2217),
                (N'Cayman Islands',2379),
                (N'Central African Republic',2218),
                (N'Chad',2219),
                (N'Channel Islands',2386),
                (N'Chile',2220),
                (N'China',2221),
                (N'Christmas Island',2412),
                (N'Cocos (Keeling) Islands',2413),
                (N'Colombia',2222),
                (N'Comoros',2223),
                (N'Congo; Democratic Republic of',2368),
                (N'Congo; Republic of',2383),
                (N'Cook Islands',2414),
                (N'Costa Rica',2226),
                (N'Cote D''Ivoire',2227),
                (N'Croatia',2228),
                (N'Cuba',2229),
                (N'Curacao',2387),
                (N'Cyprus',2230),
                (N'Czech Republic',2231),
                (N'Denmark',2232),
                (N'Djibouti',2233),
                (N'Dominica',2234),
                (N'Dominican Republic',2235),
                (N'Ecuador',2236),
                (N'Egypt',2237),
                (N'El Salvador',2238),
                (N'Equatorial Guinea',2239),
                (N'Eritrea',2240),
                (N'Estonia',2241),
                (N'Ethiopia',2242),
                (N'Falkland Islands (Malvinas)',2415),
                (N'Faroe Islands',2388),
                (N'Fiji',2243),
                (N'Finland',2244),
                (N'France',2245),
                (N'French Guiana',2416),
                (N'French Polynesia',2417),
                (N'French Southern Territories',2418),
                (N'Gabon',2246),
                (N'Gambia',2389),
                (N'Georgia',2248),
                (N'Germany',2249),
                (N'Ghana',2250),
                (N'Gibraltar',2390),
                (N'Greece',2251),
                (N'Greenland',2252),
                (N'Grenada',2253),
                (N'Guadeloupe',2419),
                (N'Guam',2376),
                (N'Guatemala',2371),
                (N'Guernsey',2420),
                (N'Guinea',2255),
                (N'Guinea-Bissau',2256),
                (N'Guyana',2257),
                (N'Haiti',2258),
                (N'Heard and McDonald Islands',2421),
                (N'Holy See (Vatican City State)',2362),
                (N'Honduras',2259),
                (N'Hong Kong',2377),
                (N'Hungary',2260),
                (N'Iceland',2261),
                (N'India',2262),
                (N'Indonesia',2263),
                (N'Iran; Islamic Republic of',2264),
                (N'Iraq',2265),
                (N'Ireland',2266),
                (N'Isle of Man',2445),
                (N'Israel',2267),
                (N'Italy',2268),
                (N'Jamaica',2269),
                (N'Japan',2270),
                (N'Jersey',2422),
                (N'Jordan',2271),
                (N'Kazakhstan',2272),
                (N'Kenya',2273),
                (N'Kiribati',2391),
                (N'Korea; Democratic People''s Republic Of (North)',2274),
                (N'Korea; Republic Of (South)',2275),
                (N'Kosovo',2392),
                (N'Kuwait',2276),
                (N'Kyrgyzstan',2277),
                (N'Lao People''s Democratic Republic',2278),
                (N'Latvia',2279),
                (N'Lebanon',2280),
                (N'Lesotho',2281),
                (N'Liberia',2282),
                (N'Libyan Arab Jamahiriya',2380),
                (N'Liechtenstein',2284),
                (N'Lithuania',2285),
                (N'Luxembourg',2286),
                (N'Macau',2287),
                (N'Macedonia',2288),
                (N'Macedonia; the Former Yugoslav Republic',2367),
                (N'Madagascar',2289),
                (N'Malawi',2290),
                (N'Malaysia',2291),
                (N'Maldives; Repulic of',2384),
                (N'Mali',2292),
                (N'Malta',2293),
                (N'Marshall Islands',2394),
                (N'Martinique',2423),
                (N'Mauritania',2294),
                (N'Mauritius',2295),
                (N'Mayotte',2393),
                (N'Mexico',2296),
                (N'Micronesia; Federated States of',2297),
                (N'Moldova; Republic of',2395),
                (N'Monaco',2299),
                (N'Mongolia',2300),
                (N'Montenegro',2396),
                (N'Montserrat',2424),
                (N'Morocco',2301),
                (N'Mozambique',2302),
                (N'Myanmar',2303),
                (N'Namibia',2304),
                (N'Nauru',2397),
                (N'Nepal',2305),
                (N'Netherlands',2306),
                (N'Netherlands Antilles',2425),
                (N'New Caledonia',2426),
                (N'New Zealand',2307),
                (N'Nicaragua',2308),
                (N'Niger',2309),
                (N'Nigeria',2310),
                (N'Niue',2427),
                (N'Norfolk Island',2428),
                (N'Northern Mariana Islands',2429),
                (N'Norway',2311),
                (N'Oman',2312),
                (N'Pakistan',2313),
                (N'Palau',2314),
                (N'Palestinian Territory; Occupied',2430),
                (N'Panama',2315),
                (N'Papua New Guinea',2316),
                (N'Paraguay',2317),
                (N'Peru',2318),
                (N'Philippines',2319),
                (N'Pitcairn',2431),
                (N'Poland',2320),
                (N'Portugal',2321),
                (N'Puerto Rico',2374),
                (N'Qatar',2322),
                (N'Reunion',2398),
                (N'Romania',2323),
                (N'Russian Federation',2324),
                (N'Rwanda',2325),
                (N'Saint Barthélemy',2432),
                (N'Saint Helena; Ascension and Tristan Da Cunha',2433),
                (N'Saint Kitts and Nevis',2399),
                (N'Saint Lucia',2326),
                (N'Saint Martin',2434),
                (N'Saint Pierre And Miquelon',2435),
                (N'Saint Vincent and Grenadines',2400),
                (N'Samoa',2401),
                (N'San Marino',2327),
                (N'Sao Tome and Principe',2403),
                (N'Saudi Arabia',2328),
                (N'Senegal',2329),
                (N'Serbia',2402),
                (N'Seychelles',2331),
                (N'Sierra Leone',2332),
                (N'Singapore',2333),
                (N'Slovakia',2334),
                (N'Slovenia',2335),
                (N'Solomon Islands',2336),
                (N'Somalia',2337),
                (N'South Africa',2338),
                (N'South Georgia and the South Sandwich Islands',2436),
                (N'Spain',2339),
                (N'Sri Lanka',2340),
                (N'Sudan',2341),
                (N'Suriname',2342),
                (N'Svalbard And Jan Mayen',2437),
                (N'Swaziland',2343),
                (N'Sweden',2344),
                (N'Switzerland',2345),
                (N'Syrian Arab Republic',2381),
                (N'Taiwan',2375),
                (N'Tajikistan',2348),
                (N'Tanzania',2349),
                (N'Thailand',2350),
                (N'Timor-Leste',2404),
                (N'Togo',2351),
                (N'Tokelau',2438),
                (N'Tonga',2405),
                (N'Trinidad and Tobago',2352),
                (N'Tunisia',2353),
                (N'Turkey',2354),
                (N'Turkmenistan',2355),
                (N'Turks and Caicos Islands',2439),
                (N'Tuvalu',2440),
                (N'Uganda',2356),
                (N'Ukraine',2357),
                (N'United Arab Emirates',2358),
                (N'United Kingdom',2359),
                (N'United States',1),
                (N'United States Minor Outlying Islands',2441),
                (N'Uruguay',2360),
                (N'Uzbekistan',2361),
                (N'Vanuatu',2406),
                (N'Venezuela; Bolivarian Republic of',2363),
                (N'Vietnam',2364),
                (N'Virgin Islands; British',2446),
                (N'Virgin Islands; U.S.',2442),
                (N'Wallis and Futuna',2443),
                (N'Western Sahara',2444),
                (N'Yemen',2382),
                (N'Zambia',2369),
                (N'Zimbabwe',2370)
        """
        
        cursor.execute(country_insert)
        connection.commit()

        candidate_metadata_insert(catalog,candidatefilter)
        
       # Company
        company_metadata = f"""
            CREATE TABLE {catalog}centralized.dbo.metaCompany (
                fieldname varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                displayName varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                RCRMFieldName varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                Remark text COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                maxLength int NULL,
                data_type varchar(100) COLLATE SQL_Latin1_General_CP1_CI_AS NULL
            )
        """

        cursor.execute(company_metadata)
        connection.commit()

        company1cols =  get_table_columns(cursor, 'BH_ClientCorporation','SqlServer',catalog,'bullhorn1')

        formatted_company_columns = [
            col for col in company1cols if col not in ('clientCorporationID')
        ]

        company_select_statement = ", ".join(formatted_company_columns)

        company_data = f"""
            select c.clientCorporationID ,{company_select_statement} ,View_clientCorporationOwner
            into {catalog}centralized.dbo.company
            from {catalog}.bullhorn1.BH_ClientCorporation c
            left join {catalog}centralized.dbo.clientCorporationOwner on clientCorporationOwner.clientCorporationID = c.clientCorporationID
            where {companyfilter}
        """

        cursor.execute(company_data)
        connection.commit()

        company_metadata_insert(catalog,companyfilter)

        # Contact

        contact_metadata = f"""
            CREATE TABLE {catalog}centralized.dbo.metaContact (
                fieldname varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                displayName varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                RCRMFieldName varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                Remark text COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                maxLength int NULL,
                data_type varchar(100) COLLATE SQL_Latin1_General_CP1_CI_AS NULL
            )
        """

        cursor.execute(contact_metadata)
        connection.commit()


        contactt1cols= get_table_columns(cursor, 'BH_Client','SqlServer',catalog,'bullhorn1')
        contactt2cols= get_table_columns(cursor, 'BH_UserContact','SqlServer',catalog,'bullhorn1')
        contactt3cols= get_table_columns(cursor, 'BH_UserAdditionalCustomFields','SqlServer',catalog,'bullhorn1')

        # Identify duplicates
        conduplicates = set(contactt1cols) & set(contactt2cols)

        # Format column names
        formatted_contact_columns = [
            f'bc.{col} as "bc.{col}"' if col in conduplicates else col for col in contactt1cols
        ] + [
            col for col in contactt2cols if col not in conduplicates
        ] + [
            col for col in contactt3cols if col not in ('userID')
        ]

        # Convert list to string
        contact_select_statement = ", ".join(formatted_contact_columns)

        contact_data = f"""
            select {contact_select_statement} , View_UserDelimitedBusinessSectors, View_UserDelimitedCategories, View_UserDelimitedCertifications, View_UserDelimitedDepartments, View_UserDelimitedSkills, View_UserDelimitedSpecialties
            into {catalog}centralized.dbo.contact
            from {catalog}.bullhorn1.BH_Client bc 
            inner join {catalog}.bullhorn1.BH_UserContact buc on buc.userID=bc.userID 
            left join {catalog}.bullhorn1.BH_UserAdditionalCustomFields uacf on uacf.userID=bc.userID
            left join {catalog}centralized.dbo.BusinessSectors on BusinessSectors.userID=bc.userID
            left join {catalog}centralized.dbo.DelimitedCategories on DelimitedCategories.userID=bc.userID
            left join {catalog}centralized.dbo.DelimitedCertifications on DelimitedCertifications.userID=bc.userID
            left join {catalog}centralized.dbo.DelimitedDepartments on DelimitedDepartments.userID=bc.userID
            left join {catalog}centralized.dbo.DelimitedSkills on DelimitedSkills.userID=bc.userID
            left join {catalog}centralized.dbo.DelimitedSpecialties on DelimitedSpecialties.userID=bc.userID
            where isDefaultContact=0 and isPrimaryOwner=1 and bc.isDeleted!=1
            """

        cursor.execute(contact_data)
        connection.commit()

        contact_metadata_insert(catalog,contactfilter)



    except Error as e:
        print(f"Error: {e}")
    
    finally:
        # if connection.is_connected():
        cursor.close()
        connection.close()
