

import json
import boto3
import os
import uuid
import base64
import pathlib
import datatier

from configparser import ConfigParser

def lambda_handler(event, context):
  try:
    print("**STARTING**")
    print("**lambda: ingredient_upload**")
    
    #
    # setup AWS based on config file:
    #
    config_file = 'nutritionapp-config.ini'
    os.environ['AWS_SHARED_CREDENTIALS_FILE'] = config_file
    
    configur = ConfigParser()
    configur.read(config_file)
    
    #
    # configure for S3 access:
    #
    s3_profile = 's3readwrite'
    boto3.setup_default_session(profile_name=s3_profile)
    
    bucketname = configur.get('s3', 'bucket_name')
    
    s3 = boto3.resource('s3')
    bucket = s3.Bucket(bucketname)
    
    #
    # configure for RDS access
    #
    rds_endpoint = configur.get('rds', 'endpoint')
    rds_portnum = int(configur.get('rds', 'port_number'))
    rds_username = configur.get('rds', 'user_name')
    rds_pwd = configur.get('rds', 'user_pwd')
    rds_dbname = configur.get('rds', 'db_name')
    
    #
    # userid from event: could be a parameter
    # or could be part of URL path ("pathParameters"):
    #

    print("**Accessing event/pathParameters**")
    
    if "userid" in event:
      userid = event["userid"]
    elif "pathParameters" in event:
      if "userid" in event["pathParameters"]:
        userid = event["pathParameters"]["userid"]
      else:
        raise Exception("requires userid parameter in pathParameters")
    else:
        raise Exception("requires userid parameter in event")
        
    print("userid:", userid)
  
    #
    # the user has sent us two parameters:
    #  1. filename of their file
    #  2. raw file data in base64 encoded string
    #
    # The parameters are coming through web server 
    # (or API Gateway) in the body of the request
    # in JSON format.
    #
    print("**Accessing request body**")
    
    if "body" not in event:
      raise Exception("event has no body")
      
    body = json.loads(event["body"]) # parse the json
    
    if "filename" not in body:
      raise Exception("event has a body but no filename")
    if "data" not in body:
      raise Exception("event has a body but no data")

    filename = body["filename"]
    datastr = body["data"]
    
    print("filename:", filename)
    print("datastr (first 10 chars):", datastr[0:10])

    #
    # open connection to the database:
    #
    print("**Opening connection**")
    
    dbConn = datatier.get_dbConn(rds_endpoint, rds_portnum, rds_username, rds_pwd, rds_dbname)

    #
    # first we need to make sure the userid is valid:
    #
    print("**Checking if userid is valid**")
    
    sql = "SELECT * FROM users WHERE userid = %s;"
    
    row = datatier.retrieve_one_row(dbConn, sql, [userid])
    
    if row == ():  # no such user
      print("**No such user, returning...**")
      return {
        'statusCode': 400,
        'body': json.dumps("no such user...")
      }
    
    print(row)
    
    username = row[1]
    
    print("**STARTING**")
    print("**lambda: upload file**")
        
        #
        # Decode the base64 data into raw bytes
        #
    base64_bytes = datastr.encode()        # string -> base64 bytes
    bytes = base64.b64decode(base64_bytes) # base64 bytes -> raw bytes
        
        #
        # Write raw bytes to the local filesystem for upload
        #
    print("**Writing local data file**")
        #
    local_filename = "/tmp/data"
        #
    with open(local_filename, "wb") as file:
        file.write(bytes)
        
        #
        # Generate unique filename in preparation for the S3 upload
        #
    print("**Preparing for upload**")
        
    basename = pathlib.Path(filename).stem
    extension = pathlib.Path(filename).suffix.lower()  # Convert to lowercase for consistent checks
        
    # Validate file extensions
    if extension not in [".jpg", ".png"]:
        raise Exception(f"Unsupported file extension: {extension}. Only .jpg, and .png are allowed.")
        
    # Generate a unique S3 bucket key
    bucketkey = "nutritionapp/" + username + "/" + basename + "-" + str(uuid.uuid4()) + extension
    print("S3 bucketkey:", bucketkey)
    
    if extension == ".jpg":
        mime_type = "image/jpeg"
    elif extension == ".png":
        mime_type = "image/png"
        
    print("Detected MIME type:", mime_type)
        
        #
        # Insert a new job record into the database
        #
    print("**Adding jobs row to database**")
    sql = """
          INSERT INTO jobs(userid, status, ingredient, originaldatafile, datafilekey)
                      VALUES(%s, %s, '', %s, %s);
        """
    datatier.perform_action(dbConn, sql, [userid, 'uploaded', filename, bucketkey])
        
        # Get the job ID
    sql = "SELECT LAST_INSERT_ID();"
    row = datatier.retrieve_one_row(dbConn, sql)
    jobid = row[0]
    print("jobid:", jobid)
        
        #
        # Upload the file to S3
        #
    print("**Uploading data file to S3**")
    bucket.upload_file(local_filename, 
                           bucketkey, 
                           ExtraArgs={
                               'ACL': 'public-read',
                               'ContentType': mime_type
                           })
        
        #
        # Return the job ID in the HTTP response
        #
    print("**DONE, returning jobid**")
    return {
            'statusCode': 200,
            'body': json.dumps(str(jobid))
        }
    
  except Exception as err:
    print("**ERROR**")
    print(str(err))
        
    return {
            'statusCode': 500,
            'body': json.dumps(str(err))
        }
