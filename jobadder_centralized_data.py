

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


# def createzohocentralizeddata():


def candidate_metadata_insert(catalog, candidatefilter):
    connection = establish_connection2('SqlServer',catalog)
    cursor = connection.cursor()

    # SQL query with SET instead of direct assignment
    phone = f"""
            DECLARE @mobile_count INT, @phone_count INT;

            SELECT @mobile_count = COUNT(*) FROM {catalog}centralized.dbo.candidate WHERE [bc.mobile] IS NOT NULL;

            SELECT @phone_count = COUNT(*) FROM {catalog}centralized.dbo.candidate WHERE [bc.phone] IS NOT NULL;

            IF @mobile_count > @phone_count
            BEGIN
                ;WITH cte AS (
                    SELECT DISTINCT CONCAT([bc.mobile], CHAR(10)) AS mobile
                    FROM {catalog}centralized.dbo.candidate
                    WHERE [bc.mobile] NOT LIKE '%[0-9]%' AND [bc.mobile] !=''
                )
                INSERT INTO {catalog}centralized.dbo.metaCandidate
                SELECT 
                    'mobile' AS source_field,
                    'mobile' AS source_value,
                    'contactnumber' AS category,
                    CONCAT(
                        (SELECT COUNT(*) FROM {catalog}centralized.dbo.candidate WHERE [bc.mobile] != ''),
                        ' records have data. ',
                        (SELECT COUNT(*) FROM {catalog}centralized.dbo.candidate WHERE [bc.mobile] NOT LIKE '%[0-9]%' and [bc.mobile]!=''),
                        ' records have invalid mobile numbers. Skipping example: ',
                        COALESCE((SELECT mobile FROM cte ORDER BY mobile DESC OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY), ''),
                        COALESCE((SELECT mobile FROM cte ORDER BY mobile OFFSET 1 ROWS FETCH NEXT 1 ROWS ONLY), ''),
                        COALESCE((SELECT mobile FROM cte ORDER BY mobile DESC OFFSET 2 ROWS FETCH NEXT 1 ROWS ONLY), ''),
                        COALESCE((SELECT mobile FROM cte ORDER BY mobile OFFSET 3 ROWS FETCH NEXT 1 ROWS ONLY), '')
                    ) AS details,
                    (SELECT MAX(LEN([bc.mobile])) FROM {catalog}centralized.dbo.candidate) AS max_length,
                    'text' AS data_type;
            END
            ELSE
            BEGIN
                ;WITH cte AS (
                    SELECT DISTINCT CONCAT([bc.phone], CHAR(10)) AS phone
                    FROM {catalog}centralized.dbo.candidate
                    WHERE [bc.phone] NOT LIKE '%[0-9]%' AND [bc.phone]!=''
                )
                INSERT INTO {catalog}centralized.dbo.metaCandidate
                SELECT 
                    'phone',
                    'phone',
                    'contactnumber',
                    CONCAT(
                        (SELECT COUNT(*) FROM {catalog}centralized.dbo.candidate WHERE [bc.phone] != ''),
                        ' records have data. ',
                        (SELECT COUNT(*) FROM {catalog}centralized.dbo.candidate WHERE [bc.phone] NOT LIKE '%[0-9]%' and [bc.phone]!=''),
                        ' records have invalid phone numbers. Skipping example: ',
                        COALESCE((SELECT phone FROM cte ORDER BY phone DESC OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY), ''),
                        COALESCE((SELECT phone FROM cte ORDER BY phone OFFSET 1 ROWS FETCH NEXT 1 ROWS ONLY), ''),
                        COALESCE((SELECT phone FROM cte ORDER BY phone DESC OFFSET 2 ROWS FETCH NEXT 1 ROWS ONLY), ''),
                        COALESCE((SELECT phone FROM cte ORDER BY phone OFFSET 3 ROWS FETCH NEXT 1 ROWS ONLY), '')
                    ),
                    (SELECT MAX(LEN([bc.phone])) FROM {catalog}centralized.dbo.candidate),
                    'text';
            END;
    """
    # Execute the query
    cursor.execute(phone)
    connection.commit()

    emailid = f"""
        WITH cte AS (
    SELECT DISTINCT CONCAT([bc.email], CHAR(10)) AS email
    FROM {catalog}centralized.dbo.candidate
    WHERE [bc.email] NOT LIKE '%@%.%' AND LEN([bc.email]) > 4
    )
    INSERT INTO {catalog}centralized.dbo.metaCandidate
    SELECT 
        'bc.email',
        'bc.email',
        'emailid',
        CONCAT(
            (SELECT COUNT(*) FROM {catalog}centralized.dbo.candidate WHERE [bc.email] != ''),
            ' records have data. ',
            (SELECT COUNT(*) FROM {catalog}centralized.dbo.candidate WHERE [bc.email] NOT LIKE '%@%.%'),
            ' records have invalid emails will skip example: ',
            (SELECT email FROM cte ORDER BY email DESC OFFSET 0 ROWS FETCH NEXT 1 ROW ONLY),
            (SELECT email FROM cte ORDER BY email OFFSET 1 ROWS FETCH NEXT 1 ROW ONLY),
            (SELECT email FROM cte ORDER BY email DESC OFFSET 2 ROWS FETCH NEXT 1 ROW ONLY),
            (SELECT email FROM cte ORDER BY email OFFSET 3 ROWS FETCH NEXT 1 ROW ONLY)
        ),
        (SELECT MAX(LEN([bc.email])) FROM {catalog}centralized.dbo.candidate),
        'text'
    """
    cursor.execute(emailid)
    connection.commit()

    summary = f"""
    insert into {catalog}centralized.dbo.metaCandidate
    select 'bc.Summary','bc.Summary','note',
    concat((select count(*) from {catalog}centralized.dbo.candidate
    where cast([bc.Summary] as nvarchar(max))!=''
    ),' records have data. Please mention if required.
Example:
',(
    select top(1) substring([bc.Summary],1,200) from {catalog}centralized.dbo.candidate
    where cast([bc.Summary] as nvarchar(max))!='' AND 
    len(cast([bc.Summary] as nvarchar(max)))>200
    )
    ),
    (select max(len(cast([bc.Summary] as nvarchar(max)))) from {catalog}centralized.dbo.candidate),
    'text'
    """

    cursor.execute(summary)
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
    select 'bc.CreatedByUserID', 'bc.CreatedByUserID','ownerid/createdby','Please mention a default owner.','',''
    UNION
    select 'bc.UpdatedByUserID', 'bc.UpdatedByUserID','updatedby','','',''    
    UNION
    select 'bc.DateCreated','bc.DateCreated','createdon','','',''
    UNION
    select 'bc.DateUpdated','bc.DateUpdated','updatedon','Will keep createdon as updatedon when it is empty.','','date'
    UNION 
    select 'position','position','position','',(select max(len(position)) from {catalog}centralized.dbo.candidate),'varchar'
    UNION
    select 'CurrentEmployer','CurrentEmployer','lastorganisation','',(select max(len(CurrentEmployer)) from {catalog}centralized.dbo.candidate),'varchar'
    UNION
    select 'source','source','source','It is a text field in rcrm. Please mention if custom dropdown is required.',(select max(len(source)) from {catalog}centralized.dbo.candidate),''
    UNION
    select 'LinkedInUrl','LinkedInUrl','LinkedInUrl','should we skip invalid urls?',(select max(len(LinkedInUrl)) from {catalog}centralized.dbo.candidate),''
    UNION
    select 'TwitterUrl','TwitterUrl','TwitterUrl','should we skip invalid urls?',(select max(len(TwitterUrl)) from {catalog}centralized.dbo.candidate),''
    UNION
    select 'FacebookUrl','FacebookUrl','FacebookUrl','should we skip invalid urls?',(select max(len(FacebookUrl)) from {catalog}centralized.dbo.candidate),''
    UNION
    select 'DateOfBirth','DateOfBirth','candidatedob','','','date'
    UNION
    select 'CurrentSalaryValue','CurrentSalaryValue','currentsalary','(select count(CurrentSalaryValue) from {catalog}centralized.dbo.candidate where {catalog}centralized.dbo.candidate is not null) reccords have data. Please mention if not required.
    We will round it off uptp 2 decimal places.','',''
    """
    cursor.execute(somebasicdetails)
    connection.commit()

    address = f"""
        with primaryA as (
        SELECT top(1)
        addressline1 ,addressline2 ,AddressSuburb ,AddressState ,AddressCountry,AddressPostcode 
        FROM {catalog}centralized.dbo.candidate
        where addressline1!='' and addressline2!='' and AddressSuburb!='' and AddressState!='' and AddressCountry!='' and AddressPostcode!='')
        ,secondaryA as (
        SELECT top(1)
        addressline1 ,addressline2 ,AddressSuburb ,AddressState ,AddressCountry,AddressPostcode 
        FROM {catalog}centralized.dbo.candidate
        order by len(concat(addressline1 ,addressline2 ,AddressSuburb ,AddressState ,AddressCountry,AddressPostcode) ) desc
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
        concat('addressline1: ',addressline1),
        concat('addressline2: ',addressline2),
        concat('AddressSuburb: ',AddressSuburb),
        concat('AddressState: ',AddressState),
        concat('AddressCountry: ',AddressCountry),
        concat('AddressPostcode: ',AddressPostcode),'',
        'We will store it as:',
        concat('Full Address: ',concat_ws(' ,',addressline1 ,addressline2 ,AddressSuburb ,AddressState ,AddressCountry,AddressPostcode)),
        concat('City: ',AddressSuburb),
        concat('State: ',AddressState),
        concat('Country: ',AddressCountry)
        )) as remark
        from example)
        insert into {catalog}centralized.dbo.metaCandidate
        select 'addressline1','addressline1','address/city/state/country',(select remark from remark),'',''
        UNION
        select 'addressline2','addressline2','address/city/state/country',(select remark from remark),'',''
        UNION  
        select 'AddressSuburb','AddressSuburb','address/city/state/country',(select remark from remark),'',''
        UNION
        select 'AddressState','AddressState','address/city/state/country',(select remark from remark),'',''
        UNION
        select 'AddressCountry','AddressCountry','address/city/state/country',(select remark from remark),'',''
        UNION
        select 'AddressPostcode','AddressPostcode','address/city/state/country',(select remark from remark),'',''
        UNION
        select 'bc.contactid','bc.contactid','','Used for migration.','',''
    """
    cursor.execute(address)
    connection.commit()



def company_metadata_insert(catalog,companyfilter):
    connection = establish_connection2('SqlServer',catalog)
    cursor = connection.cursor()

    somebasicdetails = f"""
    insert into {catalog}centralized.dbo.metaCompany
    select 'companyid','companyid','','Used for migration.','',''
    union
    select 'name','name','companyname','','',''
    union
    select 'Summary','Summary','About Company',concat((select count(*) from {catalog}centralized.dbo.company where len(cast(Summary as nvarchar(max)))>2500),' records have a length greater than 2.5k (this field supports up to 2.5k only). We will keep those in notes as well.'),'',''
    union
    select 'ParentCompanyID','ParentCompanyID','parentCompany','RCRM allows upto 2-tier heirarchy for parent-child relation.
    please mention if not required.','',''
    union 
    select 'DateCreated','DateCreated','createdon','','',''
    UNION
    select 'DateUpdated','DateUpdated','updatedon','Will keep createdon as updatedon when it is empty.','','date'
    UNION
    select 'LinkedInUrl','LinkedInUrl','LinkedInUrl','Should We skip invalid urls?',(select max(len(LinkedInUrl)) from {catalog}centralized.dbo.company),''
    UNION
    select 'TwitterUrl','TwitterUrl','TwitterUrl','Should We skip invalid urls?',(select max(len(TwitterUrl)) from {catalog}centralized.dbo.company),''
    UNION
    select 'FacebookUrl','FacebookUrl','FacebookUrl','Should We skip invalid urls?',(select max(len(FacebookUrl)) from {catalog}centralized.dbo.company),''
     UNION
    select 'OwnerUserID', 'OwnerUserID','ownerid','Please mention default owner.','',''
    UNION
    select 'CreatedByUserID', 'CreatedByUserID','createdby','','',''
    UNION
    select 'UpdatedByUserID', 'UpdatedByUserID','updatedby','','',''
    """

    cursor.execute(somebasicdetails)
    connection.commit()

#     companyaddress = f"""
#         with primaryA as (
#         SELECT top(1)
#         address1 ,address2 ,city ,state ,bc.Country ,zip 
#         FROM {catalog}centralized.dbo.company
#         left join {catalog}centralized.dbo.bh_country bc on bc.CountryId = company.countryID
#         where address1!='' and address2!='' and city!='' and state!='' and bc.Country!='' and zip!='')
#         ,secondaryA as (
#         SELECT top(1)
#         address1 ,address2 ,city ,state ,bc.Country ,zip 
#         FROM {catalog}centralized.dbo.company
#         left join {catalog}centralized.dbo.bh_country bc on bc.CountryId = company.countryID
#         order by len(concat(address1 ,address2 ,city ,state ,bc.Country ,zip) ) desc
#         )
#         ,example as( select top(1) * from (
#         SELECT 1 as rn,* from primaryA
#         union
#         SELECT 2 as rn,* from secondaryA
#         ) a order by rn asc
#         ),
#         remark as (select 
#         concat_ws('','We will concat all fields and add in full address field and city,state,country in their respective columns.

# Example:
# ',concat_ws('
# ',
#         concat('Address1: ',address1),
#         concat('Address2: ',address2),
#         concat('City: ',city),
#         concat('State: ',state),
#         concat('Country: ',country),
#         concat('zip: ',zip),'',
#         'We will store it as:',
#         concat('Full Address: ',concat_ws(' ,',address1 ,address2 ,city ,state ,Country ,zip)),
#         concat('City: ',city),
#         concat('State: ',state),
#         concat('Country: ',country)
#         )) as remark
#         from example)
#         insert into {catalog}centralized.dbo.metaCompany
#         select 'address1','address1','address/city/state/country',(select remark from remark),'',''
#         UNION
#         select 'address2','address2','address/city/state/country',(select remark from remark),'',''
#         UNION  
#         select 'city','city','address/city/state/country',(select remark from remark),'',''
#         UNION
#         select 'state','state','address/city/state/country',(select remark from remark),'',''
#         UNION
#         select 'countryID','countryID','address/city/state/country',(select remark from remark),'',''
#         UNION
#         select 'zip','zip','address/city/state/country',(select remark from remark),'',''
#     """
#     cursor.execute(companyaddress)
#     connection.commit()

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
    select 'contactid','contactid','','Used for migration.','',''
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
    """

    cursor.execute(somebasicdetails)
    connection.commit()

#     address = f"""
#         with primaryA as (
#         SELECT top(1)
#         address1 ,address2 ,city ,state ,bc.Country ,zip 
#         FROM {catalog}centralized.dbo.contact
#         left join {catalog}centralized.dbo.bh_country bc on bc.CountryId = contact.countryID
#         where address1!='' and address2!='' and city!='' and state!='' and bc.Country!='' and zip!='')
#         ,secondaryA as (
#         SELECT top(1)
#         address1 ,address2 ,city ,state ,bc.Country ,zip 
#         FROM {catalog}centralized.dbo.contact
#         left join {catalog}centralized.dbo.bh_country bc on bc.CountryId = contact.countryID
#         order by len(concat(address1 ,address2 ,city ,state ,bc.Country ,zip) ) desc
#         )
#         ,example as( select top(1) * from (
#         SELECT 1 as rn,* from primaryA
#         union
#         SELECT 2 as rn,* from secondaryA
#         ) a order by rn asc
#         ),
#         remark as (select 
#         concat_ws('','We will concat all fields and add in full address field and city,state,country in their respective columns.

# Example:
# ',concat_ws('
# ',
#         concat('Address1: ',address1),
#         concat('Address2: ',address2),
#         concat('City: ',city),
#         concat('State: ',state),
#         concat('Country: ',country),
#         concat('zip: ',zip),'',
#         'We will store it as:',
#         concat('Full Address: ',concat_ws(' ,',address1 ,address2 ,city ,state ,Country ,zip)),
#         concat('City: ',city),
#         concat('State: ',state),
#         concat('Country: ',country)
#         )) as remark
#         from example)
#         insert into {catalog}centralized.dbo.metaContact
#         select 'address1','address1','address/city/state/country',(select remark from remark),'',''
#         UNION
#         select 'address2','address2','address/city/state/country',(select remark from remark),'',''
#         UNION  
#         select 'city','city','address/city/state/country',(select remark from remark),'',''
#         UNION
#         select 'state','state','address/city/state/country',(select remark from remark),'',''
#         UNION
#         select 'countryID','countryID','address/city/state/country',(select remark from remark),'',''
#         UNION
#         select 'zip','zip','address/city/state/country',(select remark from remark),'',''
#         """
#     cursor.execute(address)
#     connection.commit()

#     emailid = f"""
#         with cte as (SELECT distinct CONCAT(email, CHAR(10)) as email
#         FROM {catalog}centralized.dbo.contact
#         WHERE email NOT LIKE '%@%.%' and len(email)>4)
#         insert into {catalog}centralized.dbo.metaContact
#         select 'email','email','emailid',
#             concat(
#             (select count(*) FROM {catalog}centralized.dbo.contact
#             where email!=''
#             ),
#             ' records have data. ',
#             (select count(*) FROM {catalog}centralized.dbo.contact
#             where email not like '%@%.%'
#             ),
#             ' records have invalid emails will skip 
# example:
# ',
#             (select email from cte
#             ORDER BY email desc
#             OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY
#             ),
#             (select email from cte
#             ORDER BY email 
#             OFFSET 1 ROWS FETCH NEXT 1 ROWS ONLY
#             ),
#             (select email from cte
#             ORDER BY email desc
#             OFFSET 2 ROWS FETCH NEXT 1 ROWS ONLY
#             ),
#             (select email from cte
#             ORDER BY email 
#             OFFSET 3 ROWS FETCH NEXT 1 ROWS ONLY
#             )
#             ),
#             (select max(len(email)) FROM {catalog}centralized.dbo.contact)
#             ,'text'
#     """
#     cursor.execute(emailid)
#     connection.commit()

def job_metadata_insert(catalog,jobfilter):	
    connection = establish_connection2('SqlServer',catalog)
    cursor = connection.cursor()


    somebasicdetails = f"""
    insert into {catalog}centralized.dbo.metaJob
    select 'joborderid','joborderid','','Used for migration.','',''
    UNION
	select 'jobTitle','jobTitle','title/name',
            concat(
            (select count(*) FROM {catalog}centralized.dbo.job
            where (jobTitle='' or jobTitle is null)),
            ' records have blank first and last name. Please mention default name if required.'
            ),
            (select max(len(jobTitle)) FROM {catalog}centralized.dbo.job)
            ,'text'
    UNION
    select 'jobdescription','jobdescription','jdtext','Used for migration.','','' 
    UNION
    select 'OwnerUserID', 'OwnerUserID','ownerid','Please mention default owner.','',''
    UNION
    select 'CreatedByUserID', 'CreatedByUserID','createdby','','',''
    UNION
    select 'UpdatedByUserID', 'UpdatedByUserID','updatedby','','',''   
    UNION
    select 'NumberOfJobs', 'NumberOfJobs','noofopennings','We will keep it 1 as default in case it is empty or blank.','',''   
    union 
    select 'DateCreated','DateCreated','createdon','','',''
    UNION
    select 'DateUpdated','DateUpdated','updatedon','Will keep createdon as updatedon when it is empty.','','date'
    UNION
    select 'ContactID','ContactID','Contact','Required to map job with contact.','','date'
    UNION
    select 'CompanyID','CompanyID','Company','Required to map job with company.','','date'
    UNION
    select 'SalaryMinValue','SalaryMinValue','annualsalarymin','will round-off it upto 2 decimal places.','',''
    UNION
    select 'SalaryMaxValue','SalaryMaxValue','annualsalarymax','will round-off it upto 2 decimal places.','',''
    """

    cursor.execute(somebasicdetails)
    connection.commit()

def assignment_metadata_insert(catalog,assignmentfilter):	
    connection = establish_connection2('SqlServer',catalog)
    cursor = connection.cursor()

    somebasicdetails = f"""
    insert into {catalog}centralized.dbo.metaAssignment
    select 'joborderid','joborderid','Job','Required to map assignment with job.','',''
    UNION
    select 'OwnerUserID', 'OwnerUserID','ownerid','Please mention default owner.','',''
    UNION
    select 'CreatedByUserID', 'CreatedByUserID','createdby','','',''
    UNION
    select 'UpdatedByUserID', 'UpdatedByUserID','updatedby','','',''   
    UNION 
    select 'DateCreated','DateCreated','createdon','','',''
    UNION
    select 'DateUpdated','DateUpdated','updatedon','Will keep createdon as updatedon when it is empty.','','date'
    UNION
    select 'ContactID','ContactID','Candidate','Required to map assignment with candidate.','','date'
    UNION
    select 'CompanyID','CompanyID','Company','Required to map assignment with company.','','date'
    """

    cursor.execute(somebasicdetails)
    connection.commit()

def note_metadata_insert(catalog):	
    connection = establish_connection2('SqlServer',catalog)
    cursor = connection.cursor()

    somebasicdetails = f"""
    insert into {catalog}centralized.dbo.metaNote
    select 'NoteID','NoteID','candidate, contact, company, job, deal','Required to map note with entities.','',''
    UNION
    select 'OwnerUserID', 'OwnerUserID','ownerid','Please mention default owner.','',''
    UNION
    select 'CreatedByUserID', 'CreatedByUserID','createdby,ownerid','Please mention a default owner.','',''
    UNION
    select 'UpdatedByUserID', 'UpdatedByUserID','updatedby','','',''   
    UNION 
    select 'DateCreated','DateCreated','createdon','','',''
    UNION
    select 'DateUpdated','DateUpdated','updatedon','Will keep createdon as updatedon when it is empty.','','date'
    """

    cursor.execute(somebasicdetails)
    connection.commit()

def deal_metadata_insert(catalog,dealfilter):	
    connection = establish_connection2('SqlServer',catalog)
    cursor = connection.cursor()

    somebasicdetails = f"""
    insert into {catalog}centralized.dbo.metaDeal
    select 'PlacementID','PlacementID','','Used for migration.','',''
    UNION
    select 'OwnerUserID', 'OwnerUserID','ownerid','Please mention default owner.','',''
    UNION
    select 'CreatedByUserID', 'CreatedByUserID','createdby,ownerid','Please mention a default owner.','',''
    UNION
    select 'UpdatedByUserID', 'UpdatedByUserID','updatedby','','',''   
    UNION 
    select 'DateCreated','DateCreated','createdon','','',''
    UNION
    select 'DateUpdated','DateUpdated','updatedon','Will keep createdon as updatedon when it is empty.','','date'
    UNION
    select 'CandidateContactID','CandidateContactID','candidate','Required to map deal with candidate.','','date'
    UNION
    select 'JobOrderID','JobOrderID','Job','Required to map job with deal.','','int'
    UNION
    select 'CompanyContactID','CompanyContactID','contact','Required to map deal with contact.','','int'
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
def createjobaddercentralizeddata(catalog, candidatefilter, companyfilter,  contactfilter, jobfilter, assignmentfilter, dealfilter):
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

        candidateDisplayNames = f"""
        with displaynames as (SELECT 
            '' columnName ,'' display,'' dateLastModified  , '' rn
            FROM {catalog}.dbo.candidate bfm )
            select * 
            into {catalog}centralized.dbo.displayCandidateNames
            from displaynames where 1=0
        """
        cursor.execute(candidateDisplayNames)
        connection.commit()


        companyDisplayNames = f"""
         with displaynames as (SELECT 
            '' columnName ,'' display,'' dateLastModified  , '' rn
            FROM {catalog}.dbo.candidate bfm )
            select * 
            into {catalog}centralized.dbo.displayCompanyNames
            from displaynames where 1=0
        """
        cursor.execute(companyDisplayNames)
        connection.commit()


        contactDisplayNames = f"""
        with displaynames as (SELECT 
            '' columnName ,'' display,'' dateLastModified  , '' rn
            FROM {catalog}.dbo.candidate bfm )
            select * 
            into {catalog}centralized.dbo.displayContactNames
            from displaynames where 1=0
        """
        cursor.execute(contactDisplayNames)
        connection.commit()
    
        JobDisplayNames = f"""
        with displaynames as (SELECT 
            '' columnName ,'' display,'' dateLastModified  , '' rn
            FROM {catalog}.dbo.candidate bfm )
            select * 
            into {catalog}centralized.dbo.displayJobNames
            from displaynames where 1=0
        """
        cursor.execute(JobDisplayNames)
        connection.commit()

        AssignmentDisplayNames = f"""
        with displaynames as (SELECT 
            '' columnName ,'' display,'' dateLastModified  , '' rn
            FROM {catalog}.dbo.candidate bfm )
            select * 
            into {catalog}centralized.dbo.displayAssignmentNames
            from displaynames where 1=0
        """
        cursor.execute(AssignmentDisplayNames)
        connection.commit()

        DealDisplayNames = f"""
        with displaynames as (SELECT 
            '' columnName ,'' display,'' dateLastModified  , '' rn
            FROM {catalog}.dbo.candidate bfm )
            select * 
            into {catalog}centralized.dbo.displayDealNames
            from displaynames where 1=0
        """
        cursor.execute(DealDisplayNames)
        connection.commit()

        #CANDIDATE   #########################################################################

        # connection = establish_connection2('SqlServer',catalog)
        # df = pd.read_sql_query(f"""select contactid, fieldid, value from {catalog}.dbo.candidatecustomfield where value is not null""", connection)
       
        # df_grouped = df.groupby(['contactid', 'fieldid'])['value'] \
        #        .agg(', '.join).reset_index()

        # # Pivot the result
        # pivoted = df_grouped.pivot(index='contactid', columns='fieldid', values='value').reset_index()
        # print(pivoted)
        # df.to_sql(
        #     name="your_table_name",     # destination table name
        #     con=connection,             # SQLAlchemy engine
        #     if_exists="replace",        # options: 'fail', 'replace', 'append'
        #     index=False                 # don’t write DataFrame index as a column
        # )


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

        candidatet1cols= get_table_columns(cursor, 'contact','SqlServer',catalog,'dbo')
        candidatet2cols= get_table_columns(cursor, 'candidate','SqlServer',catalog,'dbo')
        
        # Identify duplicates
        duplicates = set(candidatet1cols) & set(candidatet2cols)

        # Format column names
        formatted_candidate_columns = [
            f'bc.{col} as "bc.{col}"' if col in duplicates else col for col in candidatet1cols
        ] + [
            col for col in candidatet2cols if col not in duplicates
        ]

        # Convert list to string
        candidate_select_statement = ", ".join(formatted_candidate_columns)
        print(candidate_select_statement)
        candidate_data = f"""
            select {candidate_select_statement} 
            into {catalog}centralized.dbo.candidate
            from {catalog}.dbo.Candidate 
                inner join {catalog}.dbo.contact bc on bc.contactid = candidate.contactid
                where iscandidateonly = 1 
        """

        cursor.execute(candidate_data)
        connection.commit()

        candidate_metadata_insert(catalog,candidatefilter)
        
       # Company #########################################################################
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

        company1cols =  get_table_columns(cursor, 'company','SqlServer',catalog,'dbo')

        formatted_company_columns = [
            col for col in company1cols if col not in ('companyid')
        ]

        company_select_statement = ", ".join(company1cols)

        company_data = f"""
            select {company_select_statement} 
            into {catalog}centralized.dbo.company
            from {catalog}.dbo.company c
            where {companyfilter}
        """

        cursor.execute(company_data)
        connection.commit()

        company_metadata_insert(catalog,companyfilter)

        # Contact    #########################################################################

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


        contactt1cols= get_table_columns(cursor, 'contact','SqlServer',catalog,'dbo')
        # contactt2cols= get_table_columns(cursor, 'BH_UserContact','SqlServer',catalog,'bullhorn1')
        # contactt3cols= get_table_columns(cursor, 'BH_UserAdditionalCustomFields','SqlServer',catalog,'bullhorn1')

        # Identify duplicates
        # conduplicates = set(contactt1cols) & set(contactt2cols)

        formatted_contact_columns = contactt1cols

        # Convert list to string
        contact_select_statement = ", ".join(formatted_contact_columns)

        contact_data = f"""
            select {contact_select_statement} 
            into {catalog}centralized.dbo.contact
            from {catalog}.dbo.contact bc
            where isCandidateonly = 0
            """

        cursor.execute(contact_data)
        connection.commit()

        contact_metadata_insert(catalog,contactfilter)

        # JOB    #########################################################################

        job_metadata = f"""
            CREATE TABLE {catalog}centralized.dbo.metaJob (
                fieldname varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                displayName varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                RCRMFieldName varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                Remark text COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                maxLength int NULL,
                data_type varchar(100) COLLATE SQL_Latin1_General_CP1_CI_AS NULL
            )
        """

        cursor.execute(job_metadata)
        connection.commit()        

        job1cols= get_table_columns(cursor, 'joborder','SqlServer',catalog,'dbo')

        formatted_contact_columns = job1cols
        contact_select_statement = ", ".join(formatted_contact_columns)

        job_data = f"""
            select {contact_select_statement} 
            into {catalog}centralized.dbo.job
            from {catalog}.dbo.joborder bc
            """

        cursor.execute(job_data)
        connection.commit()

        job_metadata_insert(catalog,jobfilter)

        #Assignment  #########################################################################
        assignment_metadata = f"""
            CREATE TABLE {catalog}centralized.dbo.metaAssignment (
                fieldname varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                displayName varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                RCRMFieldName varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                Remark text COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                maxLength int NULL,
                data_type varchar(100) COLLATE SQL_Latin1_General_CP1_CI_AS NULL
            )
        """

        cursor.execute(assignment_metadata)
        connection.commit()        

        assignment1cols= get_table_columns(cursor, 'jobapplication','SqlServer',catalog,'dbo')

        formatted_assignment_columns = assignment1cols
        assignment_select_statement = ", ".join(formatted_assignment_columns)

        assignment_data = f"""
            select {assignment_select_statement} 
            into {catalog}centralized.dbo.assignment
            from {catalog}.dbo.jobapplication bc
            """

        cursor.execute(assignment_data)
        connection.commit()

        assignment_metadata_insert(catalog,assignmentfilter)

        #Note  #########################################################################
        note_metadata = f"""
            CREATE TABLE {catalog}centralized.dbo.metaNote (
                fieldname varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                displayName varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                RCRMFieldName varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                Remark text COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                maxLength int NULL,
                data_type varchar(100) COLLATE SQL_Latin1_General_CP1_CI_AS NULL
            )
        """

        cursor.execute(note_metadata)
        connection.commit()        

        note1cols= get_table_columns(cursor, 'note','SqlServer',catalog,'dbo')

        formatted_note_columns = note1cols
        note_select_statement = ", ".join(formatted_note_columns)

        deal_data = f"""
            select {note_select_statement} 
            into {catalog}centralized.dbo.note
            from {catalog}.dbo.note bc
            where deleted != 1
            """

        cursor.execute(deal_data)
        connection.commit()

        note_metadata_insert(catalog)

        #Deal  #########################################################################
        deal_metadata = f"""
            CREATE TABLE {catalog}centralized.dbo.metaDeal (
                fieldname varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                displayName varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                RCRMFieldName varchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                Remark text COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
                maxLength int NULL,
                data_type varchar(100) COLLATE SQL_Latin1_General_CP1_CI_AS NULL
            )
        """

        cursor.execute(deal_metadata)
        connection.commit()        

        deal1cols= get_table_columns(cursor, 'placement','SqlServer',catalog,'dbo')

        formatted_deal_columns = deal1cols
        deal_select_statement = ", ".join(formatted_deal_columns)

        deal_data = f"""
            select {deal_select_statement} 
            into {catalog}centralized.dbo.deal
            from {catalog}.dbo.placement bc
            where deleted != 1
            """

        cursor.execute(deal_data)
        connection.commit()

        deal_metadata_insert(catalog,dealfilter)
    except Error as e:
        print(f"Error: {e}")
    
    finally:
        # if connection.is_connected():
        cursor.close()
        connection.close()
