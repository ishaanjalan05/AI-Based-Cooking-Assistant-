
import json
import openai
import boto3
import os
import uuid
import base64
import pathlib
import datatier
import urllib.parse
import string

from configparser import ConfigParser

def lambda_handler(event, context):
  try:
    print("**STARTING**")
    print("**lambda: recipe_generator**")

    # Setup OpenAI API key
    openai.api_key = os.environ['OPENAI_API_KEY']

    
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
    print("**lambda: recipe generator**")



    sql = """
        SELECT ingredient from jobs where userid = %s
    """
    status_message = "processing - starting"

    rows = datatier.retrieve_all_rows(dbConn, sql, [userid])

    if not rows:
            raise Exception("No ingredients found for the given user")
    ingredients = ""
    for row in rows:
      ingredients = ingredients + row[0] + ". "

    print("**Querying ChatGPT for a recipe**")

    #CHAT GPT find ingredients make recipe
    # Construct the prompt
    prompt = f"""
        This was returned by AWS Rekognition:

        {ingredients}

        Find one ingredient from each list of items I am giving you: a list of items counts as items separated by commas until a fullstop. I'm looking for only ingredients so just remember those specific ingredient/ingredients in this list. 

        Now using that give me a recipe that utilizes the ingredients you determined above (DO NOT provide descriptions of ingredients such as "boneless, skinless" just say what it is "chicken breast"). Respond with that recipe only.
        
        Follow a format like this 
        
        Recipe: Cheese Pasta with Fresh Vegetables

Ingredients:
- 200g pasta (any type)
- 1 cup shredded cheese (cheddar or mozzarella)
- 1 cup mixed vegetables (e.g., bell peppers, broccoli, or carrots)
- 1/2 cup fresh leafy greens (e.g., spinach or arugula)

Instructions:
Bring a pot of salted water to a boil and cook the pasta according to package instructions. Drain and set aside.
In a large skillet, sauté the mixed vegetables in olive oil over medium heat until tender.
Add the leafy greens to the skillet and cook for an additional 2 minutes until wilted.
Reduce heat to low and stir in the shredded cheese until melted and creamy.
Toss the cooked pasta with the vegetable and cheese mixture until well coated.
Serve hot, garnished with extra cheese or herbs if desired."""

    # Query ChatGPT
    try:
      response = openai.ChatCompletion.create(
          model="gpt-3.5-turbo",
          messages=[
              {"role": "user", "content": prompt}
          ],
          max_tokens=300,  # Adjust token limit based on your needs
          temperature=0.7  # Controls randomness in responses
      )

      # Extract the recipe from the response
      recipe = response['choices'][0]['message']['content'].strip()

    except Exception as e:
      print("Error querying ChatGPT:", str(e))
      return None
    
    print(recipe)


    #
    #
    # done!
    #
    # respond in an HTTP-like way, i.e. with a status
    # code and body in JSON format:
    #
    print("**DONE, returning success**")
    
    response = {
      'statusCode': 200,
      'body': json.dumps({
          "message": "Recipe successfully generated",
          "recipe": recipe
      })
    }
    return response 

    
  #
  # on an error, try to upload error message to S3:
  #
  except Exception as err:
    print("**ERROR**")
    print(str(err))
    return {
      'statusCode': 500,
      'body': json.dumps(str(err))
    }
