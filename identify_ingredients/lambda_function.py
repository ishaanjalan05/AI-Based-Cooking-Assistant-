

import json
import boto3
import os
import uuid
import base64
import pathlib
import datatier
import urllib.parse
import string

from configparser import ConfigParser
from pypdf import PdfReader

def lambda_handler(event, context):
  try:
    print("**STARTING**")
    print("**lambda: identify_ingrediets**")
    
    # 
    # in case we get an exception, initial this filename
    # so we can write an error message if need be:
    #
    bucketkey_results_file = ""
    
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
    # this function is event-driven by a image being
    # dropped into S3. The bucket key is sent to 
    # us and obtain as follows:
    #
    bucketkey = urllib.parse.unquote_plus(event['Records'][0]['s3']['object']['key'], encoding='utf-8')
    
    print("bucketkey:", bucketkey)
      
    extension = pathlib.Path(bucketkey).suffix
    
    # Check if the file extension is valid
    if extension not in [".jpg", ".png"]:
        raise Exception("Skipping file with unsupported extension: {extension}")
    
    #bucketkey_results_file = bucketkey[0:-4] + ".txt"
    
    #print("bucketkey results file:", bucketkey_results_file)
      
    #
    # download PDF from S3 to LOCAL file system:
    #
    print("**DOWNLOADING '", bucketkey, "'**")

    #
    # TODO #1 of 8: where do we write local files? Replace
    # the ??? with the local directory where we have access.
    #
    local_img = "/tmp/data.{extension}"
    
    bucket.download_file(bucketkey, local_img)

    #
    # open LOCAL pdf file:
    #
    
    #reader = PdfReader(local_pdf)
    #number_of_pages = len(reader.pages)

    #REKOGNITION

    #
    # TODO #2 of 8: update status column in DB for this job,
    # change the value to "processing - starting". Use the
    # bucketkey --- stored as datafilekey in the table ---
    # to identify the row to update. Use the datatier.
    #
    # open connection to the database:
    #
    print("**Opening DB connection**")
    #
    dbConn = datatier.get_dbConn(rds_endpoint, rds_portnum, rds_username, rds_pwd, rds_dbname)
    #
    sql = """
        UPDATE jobs
        SET status = %s
        WHERE datafilekey = %s;
    """
    status_message = "processing - starting"
    datatier.perform_action(dbConn, sql, [status_message, bucketkey])
    #

   # Process the image using AWS Rekognition
    rekognition = boto3.client('rekognition')
    with open(local_img, 'rb') as image_file:
        print("**CALLING AWS REKOGNITION**")
        response = rekognition.detect_labels(
            Image={'Bytes': image_file.read()},
            MaxLabels=10,  # Adjust to control the number of labels returned
            MinConfidence=80  # Adjust the confidence threshold as needed
        )
    
    # Process Rekognition response
    labels = response.get('Labels', [])
    print("Rekognition Labels Detected:")
    for label in labels:
        print(f"Label: {label['Name']}, Confidence: {label['Confidence']:.2f}%")
        
    
    # 
    # The last step is to update the database to change
    # the status of this job, and store the results
    # bucketkey for download:
    #
    # TODO #7 of 8: update both the status column and the 
    # resultsfilekey for this job in the DB. The job is 
    # identified by the bucketkey --- datafilekey in the 
    # table. Change the status to "completed", and set
    # resultsfilekey to the contents of your variable
    # bucketkey_results_file.
    #
    # Extract only label names and format them as a comma-separated string
    ingredient_names = ", ".join([label['Name'] for label in labels])

    # Debugging: Print the formatted ingredient names
    print("Formatted Ingredients:", ingredient_names)

    # Update the database
    sql = """
      UPDATE jobs
      SET status = %s, ingredient = %s
      WHERE datafilekey = %s;
    """
    status_message = "completed"
    datatier.perform_action(dbConn, sql, [status_message, ingredient_names, bucketkey])
    #

    #
    # done!
    #
    # respond in an HTTP-like way, i.e. with a status
    # code and body in JSON format:
    #
    print("**DONE, returning success**")
    
    return {
      'statusCode': 200,
      'body': json.dumps("success")
    }
    
  #
  # on an error, try to upload error message to S3:
  #
  except Exception as err:
    print("**ERROR**")
    print(str(err))

    #
    # update jobs row in database:
    #
    # TODO #8 of 8: open connection, update job in database
    # to reflect that an error has occurred. The job is 
    # identified by the bucketkey --- datafilekey in the 
    # table. Set the status column to 'error' and set the
    # resultsfilekey column to the contents of the variable
    # bucketkey_results_file.
    #
    dbConn = datatier.get_dbConn(rds_endpoint, rds_portnum, rds_username, rds_pwd, rds_dbname)
    #
    sql = """
        UPDATE jobs
        SET status = %s, ingredients = %s
        WHERE datafilekey = %s;
    """
    status_message = "error"
    datatier.perform_action(dbConn, sql, [status_message, "No Detection", bucketkey])
    #

    #
    # done, return:
    #    
    return {
      'statusCode': 500,
      'body': json.dumps(str(err))
    }
