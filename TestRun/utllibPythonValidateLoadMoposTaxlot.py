import json
import os
import glob
import datetime
import sqlalchemy
from sqlalchemy.sql import text
import pandas as pd
import shutil
import fnmatch
import smtplib
from email.message import EmailMessage
from pretty_html_table import build_table
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders

file_nms = []
configfile = 'E:\\Apps\\Console\\IDH\\PythonScripts\\Config\\MoposTaxlotLoaderconfigfile.json'
v_errormessage = ''
MEdt = None
TaxlotNPositionExtractDestPath =  None
fmtTaxlotNPositionExtractDestPath = None
TaxlotNPositionExtractDownStreamDestPath = None
fmtTaxlotNPositionExtractDownStreamDestPath = None

with open(configfile, 'r') as f:
    configdata = f.read()
    config_data_recs = json.loads(configdata)
    arch_dest = config_data_recs['ArchiveFilePath']
    file_path = config_data_recs['SourceFilePath']
    file_pattern = file_path + "\\*.json"
    logfile = config_data_recs['LogFile']
    log_dest = config_data_recs['LogFilePath']
    hostname = config_data_recs['DBServer']
    EmailNotifyAll = config_data_recs['EmailNotifyAll']
    EmailNotifyLockDown = config_data_recs['EmailNotifyLockDown']
    DecodeValue_10 = config_data_recs['10']
    DecodeValue_20 = config_data_recs['20']
    DecodeValue_30 = config_data_recs['30']
    MsgFrom = config_data_recs['MsgFrom']
    MoPosTaxlotQueryALLData = config_data_recs['MoPosTaxlotQueryALLData']
    MoPosPositionQueryALLData = config_data_recs['MoPosPositionQueryALLData']
    TaxlotNPositionExtractDestPath = config_data_recs['TaxlotNPositionExtractDestPath']
    EmailNotifyTaxlotNPositionExtract = config_data_recs['EmailNotifyTaxlotNPositionExtract']
    TaxlotNPositionExtractDownStreamDestPath = config_data_recs['TaxlotNPositionExtractDownStreamDestPath']
    MoPosExceptionsQuery = config_data_recs['MoPosExceptionsQuery']
    MoPosTaxlotAdjustmentsQuery = config_data_recs['MoPosTaxlotAdjustmentsQuery']
    MoPosSecurityAdjustmentsQuery = config_data_recs['MoPosSecurityAdjustmentsQuery']
    MoPosDervAdjustmentsQuery = config_data_recs['MoPosDervAdjustmentsQuery']
    MoPosAltsAdjustmentsQuery = config_data_recs['MoPosAltsAdjustmentsQuery']
    MoPosAnalyticsAdjustmentsQuery = config_data_recs['MoPosAnalyticsAdjustmentsQuery']
    MoPosDashBoardExtracts = config_data_recs['MoPosDashBoardExtracts']
    MoPosDashBoardExtractZipFlNm = config_data_recs['MoPosDashBoardExtractZipFlNm']
    MoPosDashBoardExtractArchivePath = config_data_recs['MoPosDashBoardExtractArchivePath']
    GetBizDtQry = config_data_recs['GetBizDtQry']
    LastBusinessdateofMonthQuery = config_data_recs['LastBusinessdateofMonthQuery']    

def log_env_var():
    msg = "Config file has been identified with the following Environment variables: "
    writelog(msg)
    msg = "\t Archiving Dest : " + arch_dest
    writelog(msg)
    msg = "\t LogFile : " + logfile
    writelog(msg)
    msg = "\t HostName : " + hostname
    writelog(msg)
    msg = "\t Source File Path/Pattern : " + file_pattern
    writelog(msg)

class ExceptionHandler(Exception):
    "Generic Exception Handler"
    pass

def validate():
    dir_path = file_path
    count = len(fnmatch.filter(os.listdir(dir_path), '*.json'))

    try:
        if count == 0:
            raise ExceptionHandler
        else:
            msg = "Validating for No File Error ....File found : Status : passed"
            writelog(msg)
    except ExceptionHandler as e:
        msg = "Exception occurred: No File have been found in the TriggerFiles folder"
        writelog(msg)
        raise ExceptionHandler(msg) from e

    try:
        if count > 1:
            raise ExceptionHandler
        else:
            msg = "Validating for Multiple File Error ....Single file found : Status : passed"
            writelog(msg)
    except ExceptionHandler as e:
        msg = "Exception occurred: Multiple Files (" + str(count) +"), has been found in the TriggerFiles folder"
        writelog(msg)
        raise ExceptionHandler(msg) from e      
    
    
    try:
        if count > 1:
            raise ExceptionHandler
        else:
            msg = "Validating for Multiple File Error ....Single file found : Status : passed"
            writelog(msg)
    except ExceptionHandler as e:
        msg = "Exception occurred: Multiple Files (" + str(count) +"), has been found in the TriggerFiles folder"
        writelog(msg)
        raise ExceptionHandler(msg) from e        
        
    try:
        fl_nms = getjsonfilenames()
        for fl_nm in fl_nms:
            json_data_list = getjsondata(fl_nm)
            for i in range(len(json_data_list)):
                RunID = json_data_list['RunID']
                Runid_int_Y_N = isinstance(RunID,int)
                if Runid_int_Y_N != True:
                    raise ExceptionHandler
        msg = "Validating Non-integer values for RunID ....Only Integer values found : Status : passed"
        writelog(msg)            
    except ExceptionHandler as e:
        msg = "Exception occurred : non-integer value `" + str(RunID) + "` has been found for Runid" 
        writelog(msg)
        raise ExceptionHandler(msg) from e

def getjsondata(fl_nm):
    try:
        with open(fl_nm, 'r') as f:
            jsondata = f.read()
            json_data_recs = json.loads(jsondata)
            return json_data_recs
    except BaseException as e:
        msg = 'Reading JSON file failed  ErrorName: ' + str(e.__class__.__name__) + '  ErrorMsg: ' + str(e)
        writelog(msg)
        raise e

class EST5EDT(datetime.tzinfo):

    def utcoffset(self, dt):
        return datetime.timedelta(hours=-5) + self.dst(dt)

    def dst(self, dt):
        d = datetime.datetime(dt.year, 3, 8)        #2nd Sunday in March
        self.dston = d + datetime.timedelta(days=6-d.weekday())
        d = datetime.datetime(dt.year, 11, 1)       #1st Sunday in Nov
        self.dstoff = d + datetime.timedelta(days=6-d.weekday())
        if self.dston <= dt.replace(tzinfo=None) < self.dstoff:
            return datetime.timedelta(hours=1)
        else:
            return datetime.timedelta(0)

    def tzname(self, dt):
        return 'EST5EDT'

def gettimenow():
    return datetime.datetime.now(tz=EST5EDT())

def getjsonfilenames():
    for file_nm in glob.glob(file_pattern):
        file_nms.append(file_nm)
    return file_nms

def writelog(msg,p_LoadTaxlot_sp=False):
    global logfile
    count = len(fnmatch.filter(os.listdir(log_dest), 'MoposTaxlotValidateNLoadLog*.*'))
    if p_LoadTaxlot_sp:
        v_logfile = fnmatch.filter(os.listdir(log_dest), 'MoposTaxlotValidateNLoadLog*.*')
        logfile = log_dest+'\\'+v_logfile[0]

    with open(logfile,'a') as f:
        msg = str(gettimenow()) +'\t' +msg
        f.write('\n')
        f.write(msg)

def execute_sp(p_exe_cmd,RunId,p_validate_sp=True):
    engine = sqlalchemy.create_engine(
        f'mssql+pyodbc://{hostname}/IDHPROD?trusted_connection=yes&driver=ODBC Driver 17 for SQL Server')
    connection = engine.raw_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(p_exe_cmd, RunId)
        cursor.close()
        connection.commit()
    except BaseException as e:
        msg = 'SP execution failed   ErrorName: ' + str(e.__class__.__name__) + '  ErrorMsg: ' + str(e)
        writelog(msg)
        msg = 'File Processing Completed for Validating Mopos Taxlot , with errors '
        writelog(msg)
        if p_validate_sp:
            rename_arch_fl(log_dest)
        raise e
    finally:
        connection.close()

def rename_arch_fl(arch_dest):
    os.chdir(arch_dest)
    arch_dest = arch_dest + '\\*.*'
    list_of_files = glob.glob(arch_dest)

    try:
        if len(list_of_files) == 0:
            raise ExceptionHandler
        else:
            msg = "Validating for No File Error ....File found : Status : passed"
            writelog(msg)
    except ExceptionHandler as e:
        msg = "Exception occurred: No File have been found in the Archive folder"
        writelog(msg)
        raise ExceptionHandler(msg) from e
    
    latest_file = max(list_of_files, key=os.path.getmtime)
    fullfilename, file_extension = os.path.splitext(latest_file)
    filename = os.path.splitext(os.path.basename(latest_file))[0]
    ft = "%Y%m%dT%H%M%S%z"
    dt = datetime.datetime.now().strftime(ft)
    filename = filename + '-' + dt + file_extension
    oldname = os.path.basename(latest_file)
    newname = filename
    os.rename(oldname, newname)

def send_dashboard_extracts_attachment_mail(p_businessdt):
    message = MIMEMultipart()                                                          
    v_businessdt = str(p_businessdt)                                    
    body_content = "Hi Team ,  \n\n Please find the attached MoPos Dashboard extracts of Exceptions and Adjustments after the Final Lock Down . \n\n Thank you, \n  IT Team"
    message['Subject'] = f'MoPos Dashboard Extracts for the Month : {v_businessdt}'.format(v_businessdt)
    message['To'] = EmailNotifyTaxlotNPositionExtract
    message['From'] = MsgFrom
    message.attach(MIMEText(body_content, "plain"))
    filename = MoPosDashBoardExtractZipFlNm
    with open(filename, "rb") as attachment:
        part = MIMEBase("application", "octet-stream")
        part.set_payload(attachment.read())

    encoders.encode_base64(part)
    part.add_header("Content-Disposition", f"attachment; filename= {filename.split('\\')[-1]}")
    message.attach(part)
    s = smtplib.SMTP('mail.apollolp.com')

    s.send_message(message)
    s.quit()
    msg = '\t Confirmation mail for Dashboard extracts of exceptions and adjustments has been send '
    writelog(msg)

def GetDFFromUSP(p_exe_cmd):
    engine = sqlalchemy.create_engine(
        f'mssql+pyodbc://{hostname}/IDHPROD?trusted_connection=yes&driver=ODBC Driver 17 for SQL Server')
    connection = engine.raw_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(p_exe_cmd)
        results = cursor.fetchall()
        df = pd.DataFrame.from_records(results)
        cursor.close()
        connection.commit()        
        df.columns = ['SecurityID','PortfolioCode','LotNum','LegalEntityCode','InvestorCode','AccountingBasis','AdjustmentDescription','AdditiveOrReplaceFlag','AdjustmentIdentifier','FieldName','FieldValue','Source','Status','CreatedBy','VerifiedBy','AdjustmentTimestamp','AccountingPeriod','AcqTradeAdvice','ReferenceNumber','GeneralLedgerGroupNum','Comments','PortfolioCheck','BasisCheck']
        os.chdir(MoPosDashBoardExtracts)
        return df        
    except BaseException as e:
        msg = 'SP execution failed   ErrorName: ' + str(e.__class__.__name__) + '  ErrorMsg: ' + str(e)
        writelog(msg)
        msg = 'File Processing Completed for GetDFFromUSP , with errors '
        writelog(msg)
        raise e
    finally:
        connection.close()


def compress_folder(folder_path, output_path):
    shutil.make_archive(output_path, 'zip', folder_path)
    
def GenAllUIExtracts():
    global MEdt
    df = get_qry_op_df(GetBizDtQry)
    if df.shape[0] != 0:
        MEdt = df['BusinessDate'].iat[0]


    os.chdir(MoPosDashBoardExtracts)

    MoPosExceptionsQueryDF = get_qry_op_df(MoPosExceptionsQuery)
    MoPosExceptionsQueryDF.to_excel('MoPosExceptionsData.xlsx', index=False, header=True)
    rename_fl(MoPosDashBoardExtracts, fl_pattern='*.*', MEdt=MEdt)   

    p_exe_cmd = 'EXECUTE Mopos.pGenerateTaxLotAdjustExtract'
    
    MoPosTaxlotAdjustmentsQueryDF = GetDFFromUSP(p_exe_cmd)
    MoPosTaxlotAdjustmentsQueryDF.to_excel('MoPosTaxlotAdjustmentsData.xlsx', index=False, header=True)
    rename_fl(MoPosDashBoardExtracts, fl_pattern='*.*', MEdt=MEdt)

    MoPosSecurityAdjustmentsQueryDF = get_qry_op_df(MoPosSecurityAdjustmentsQuery)
    MoPosSecurityAdjustmentsQueryDF.to_excel('MoPosSecurityAdjustmentsData.xlsx', index=False, header=True)
    rename_fl(MoPosDashBoardExtracts, fl_pattern='*.*', MEdt=MEdt)

    MoPosDervAdjustmentsQueryDF = get_qry_op_df(MoPosDervAdjustmentsQuery)
    MoPosDervAdjustmentsQueryDF.to_excel('MoPosDervAdjustmentsData.xlsx', index=False, header=True)
    rename_fl(MoPosDashBoardExtracts, fl_pattern='*.*', MEdt=MEdt)

    MoPosAltsAdjustmentsQueryDF = get_qry_op_df(MoPosAltsAdjustmentsQuery)
    MoPosAltsAdjustmentsQueryDF.to_excel('MoPosAltsAdjustmentsData.xlsx', index=False, header=True)
    rename_fl(MoPosDashBoardExtracts, fl_pattern='*.*', MEdt=MEdt)

    MoPosAnalyticsAdjustmentsQueryDF = get_qry_op_df(MoPosAnalyticsAdjustmentsQuery)
    MoPosAnalyticsAdjustmentsQueryDF.to_excel('MoPosAnalyticsAdjustmentsData.xlsx', index=False, header=True)
    rename_fl(MoPosDashBoardExtracts, fl_pattern='*.*', MEdt=MEdt)    


def archive_clean():
    
    filename = MoPosDashBoardExtractZipFlNm
    if os.path.isfile(filename):
        os.remove(filename)      

    src_dir_path = MoPosDashBoardExtracts
    tgt_dir_path = MoPosDashBoardExtractArchivePath
    copy_or_move_file(src_dir_path, tgt_dir_path, 'copy')
    folder_path = MoPosDashBoardExtracts
    for filename in os.listdir(folder_path):
        file_path = os.path.join(folder_path, filename)
        if os.path.isfile(file_path):
            os.remove(file_path)

def archive_file(src_file):
    try:
        shutil.move(src_file, arch_dest)
        rename_arch_fl(arch_dest)
    except BaseException as e:
        msg = 'Archiving failed   ErrorName: ' + str(e.__class__.__name__) + '   ErrorMsg: ' + str(e)
        writelog(msg)
        raise e

def send_mail(p_runid,p_businessdt,p_df):
    msg = EmailMessage()
    v_businessdt = str(p_businessdt)[0:10]
    body_content = ('''
Hi Team , <br> <br>     
     MoPos Taxlot and Position DataLoad has been completed for the Month  , ''') + v_businessdt + ''' <br> <br> {0} <br> <br> <br>        
            Thank you, <br>
            IT Team 
                    '''.format(build_table(p_df, "blue_light", width="auto",
                                           font_family="Open Sans",
                                           font_size="13px",
                                           text_align="justify"))

    try:
        if int(p_runid) == 10:
            msg['Subject'] = f'MoPos Taxlot and Position Data Load : ' + DecodeValue_10  + ' - ' + v_businessdt
            msg['To'] = EmailNotifyAll
        elif p_runid == 20:
            msg['Subject'] = f'MoPos Taxlot and Position Data Load : ' + DecodeValue_20  + ' - ' + v_businessdt
            msg['To'] = EmailNotifyAll
        elif p_runid == 30:
            msg['Subject'] = f'MoPos Taxlot and Position Data Load : ' + DecodeValue_30  + ' - ' + v_businessdt
            msg['To'] = EmailNotifyLockDown
            
            #Generate Taxlot and Position Extract and Send mail as this is the Final LockDown
            GenTaxlotNPositionExtract()
            p_businessdt = MEdt
            send_extracts_mail(p_businessdt)
            
            #Generate All Dashboard Extracts on Exceptions and Adjustments 
            GenAllUIExtracts()
            compress_folder(MoPosDashBoardExtracts, MoPosDashBoardExtracts)
            send_dashboard_extracts_attachment_mail(MEdt)
            archive_clean()

        msg.set_content(body_content)
        msg['From'] = MsgFrom
        msg.add_alternative(body_content, subtype="html")
        s = smtplib.SMTP('mail.apollolp.com')
        s.send_message(msg)
        s.quit()
    except BaseException as e:
        msg = 'Sending mail  failed   ErrorName: ' + str(e.__class__.__name__) + '   ErrorMsg: ' + str(e)
        writelog(msg)
        raise e

def get_latest_file(arch_dest):
    os.chdir(arch_dest)
    arch_dest_file_patt = arch_dest + '\\*.json'
    list_of_files = glob.glob(arch_dest_file_patt)
    
    try:
        if len(list_of_files) == 0:
            raise ExceptionHandler
        else:
            msg = "Validating for No File Error ....File found : Status : passed"
            writelog(msg)
    except ExceptionHandler as e:
        msg = "Exception occurred: No File have been found in the Trigger folder"
        writelog(msg)
        raise ExceptionHandler(msg) from e    
    
    
    latest_file = max(list_of_files, key=os.path.getmtime)
    fullfilename, file_extension = os.path.splitext(latest_file)
    filename = os.path.splitext(os.path.basename(latest_file))[0]
    return latest_file
    

def execute_qry(p_qry):
    global v_errormessage
    try:
        db = 'IDHPROD'
        driver = 'ODBC Driver 17 for SQL Server'
        engine = sqlalchemy.create_engine('mssql+pyodbc://{}/{}?driver={}'.format(hostname, db, driver))
        #Validating Loaded Data
        msg = '\t \t Validating Loaded Data - Started'
        writelog(msg)
        df = pd.read_sql_query(p_qry, engine)
        if df.empty:
            v_errormessage = 'SUCCESS'
        else:
            v_errormessage = df['ErrorMessage'].iat[0]

        if v_errormessage != 'SUCCESS':
            raise BaseException(v_errormessage)

        msg = '\t \t  Validating Loaded Data - Completed'
        writelog(msg)
    except BaseException as e:
        msg = '\t \t ' + v_errormessage
        writelog(msg)
        raise e  

def get_qry_op_df(p_qry):
    global MEdt
    try:
        db = 'IDHPROD'
        driver = 'ODBC Driver 17 for SQL Server'
        engine = sqlalchemy.create_engine('mssql+pyodbc://{}/{}?driver={}'.format(hostname, db, driver))
        df = pd.read_sql_query(p_qry, engine)
        return df
    except BaseException as e:
        msg = 'Execution failed for get_qry_op_df to get query output   ErrorName: ' + str(
            e.__class__.__name__) + '  ErrorMsg: ' + str(e)
        writelog(msg)
        raise e


def rename_fl(fl_dest, fl_pattern='*.*',MEdt=None):
    os.chdir(fl_dest)
    arch_dest = fl_dest + '\\*.*'
    if fl_pattern == 'txt':
        arch_dest = fl_dest + '\\*.txt'
    elif fl_pattern == 'csv':
        arch_dest = fl_dest + '\\*.csv'
    elif fl_pattern == 'xlsx':
        arch_dest = fl_dest + '\\*.xlsx'

    list_of_files = glob.glob(arch_dest)
    latest_file = max(list_of_files, key=os.path.getmtime)
    fullfilename, file_extension = os.path.splitext(latest_file)
    filename = os.path.splitext(os.path.basename(latest_file))[0]
    ft = "%Y%m%dT%H%M%S%z"
    dt = datetime.datetime.now().strftime(ft)
    filename = filename + '-' + str(MEdt) + '-' + dt + file_extension
    oldname = os.path.basename(latest_file)
    newname = filename
    os.rename(oldname, newname)

def create_folder(ppath):
    if not os.path.exists(ppath):
        os.mkdir(ppath)
        msg = '\t Folder Created : ' + str(ppath)
        writelog(msg)
    else:
        msg = '\t Folder Exists : ' + str(ppath)
        writelog(msg)

def GenTaxlotNPositionExtract():
    global MEdt
    global TaxlotNPositionExtractDestPath
    global fmtTaxlotNPositionExtractDestPath
    global TaxlotNPositionExtractDownStreamDestPath
    global fmtTaxlotNPositionExtractDownStreamDestPath

    TaxlotDF = get_qry_op_df(MoPosTaxlotQueryALLData)

    LastBusinessdateofMonthQueryDF = get_qry_op_df(LastBusinessdateofMonthQuery)    
    if LastBusinessdateofMonthQueryDF.shape[0] != 0:
        MEdt = LastBusinessdateofMonthQueryDF['LastBusinessdateofMonth'].iat[0]

    fMEdt = MEdt.replace('/', '-')    
    fTaxlotNPositionExtractDestPath = TaxlotNPositionExtractDestPath + '\\' + fMEdt    

    create_folder(fTaxlotNPositionExtractDestPath)
    fmtTaxlotNPositionExtractDestPath = fTaxlotNPositionExtractDestPath
    PositionDF = get_qry_op_df(MoPosPositionQueryALLData)

    taxlotflnm = fTaxlotNPositionExtractDestPath + '\\' + 'ISGMoPosTaxlot.xlsx'
    Positionflnm = fTaxlotNPositionExtractDestPath + '\\' + 'ISGMoPosPosition.xlsx'

    #Create Taxlot Extract in Excel Format
    TaxlotDF.to_excel(taxlotflnm, index=False, header=True)
    rename_fl(fTaxlotNPositionExtractDestPath, fl_pattern='*.*', MEdt=fMEdt)
    msg = '\t Taxlot Extracts generated : '
    writelog(msg)

    #Create Position Extract in Excel Format
    PositionDF.to_excel(Positionflnm, index=False, header=True)
    rename_fl(fTaxlotNPositionExtractDestPath, fl_pattern='*.*', MEdt=fMEdt)

    #Assign it as Global Variable to be used for mailing
    TaxlotNPositionExtractDestPath = fTaxlotNPositionExtractDestPath
    msg = '\t Position Extracts generated : '
    writelog(msg)
    
    #Copy it to DownstreamArchiveFolder
    split_list = fMEdt.split('-')
    fdownstreamMEdt = split_list[2] + '-' + split_list[0] + '-' + split_list[1]
    fmtTaxlotNPositionExtractDownStreamDestPath = TaxlotNPositionExtractDownStreamDestPath + '\\' + fdownstreamMEdt    
    copy_or_move_file(fTaxlotNPositionExtractDestPath, fmtTaxlotNPositionExtractDownStreamDestPath, 'copy')    


def send_extracts_mail(p_businessdt):
    global fmtTaxlotNPositionExtractDownStreamDestPath
    msg = EmailMessage()
    p_businessdt = p_businessdt.replace('/', '-')
    v_businessdt = str(p_businessdt)
    #Create HyperLink for mail body
    hyperlink_format = '<a href="{link}">{text}</a>'
    link = fmtTaxlotNPositionExtractDownStreamDestPath
    text = fmtTaxlotNPositionExtractDownStreamDestPath
    fmtTaxlotNPositionExtractDownStreamDestPath = hyperlink_format.format(link=link, text=text)
    body_content = "Hi Team ,  <br> <br> MoPos Taxlot and Position extracts after the Final Lock Down has been generated successfully and is available at the below path . <br> <br>" + fmtTaxlotNPositionExtractDownStreamDestPath + "  <br> <br> Thank you, <br>  IT Team"
    msg['Subject'] = f'MoPos Taxlot and Position Extracts for the Month : {v_businessdt}'.format(v_businessdt)
    msg['To'] =  EmailNotifyTaxlotNPositionExtract
    msg['From'] = MsgFrom
    msg.add_alternative(body_content, subtype="html")
    s = smtplib.SMTP('mail.apollolp.com')
    s.send_message(msg)
    s.quit()
    msg = '\t Confirmation mail for extracts has been send '
    writelog(msg)

def copy_or_move_file(src_dir_path, tgt_dir_path, fl_copy_move):
    # Define source and destination directories
    src = src_dir_path
    dest = tgt_dir_path

    try:
        if not os.path.exists(src):
            raise BaseException('Execution failed for copy_or_move_file as src path  doesnt exist')

        if not os.path.exists(dest):
            raise BaseException('Execution failed for copy_or_move_file as dest path  doesnt exist')

        # Get a list of files in the source directory
        src_files = os.listdir(src)

        # Copy regular files from source to destination
        for file_name in src_files:
            full_file_name = os.path.join(src, file_name)

            if os.path.isfile(full_file_name):
                if fl_copy_move == 'copy':
                    shutil.copy(full_file_name, dest)
                elif fl_copy_move == 'move':
                    msg = '\t Moving the Extract , ' + file_name + ' , to DownStream Archive folders'
                    writelog(msg)
                    shutil.move(full_file_name, arch_dest)

    except BaseException as e:
        msg = 'Execution failed for copy_or_move_file    ErrorName: ' + str(
            e.__class__.__name__) + '  ErrorMsg: ' + str(e)
        writelog(msg)
        raise e


