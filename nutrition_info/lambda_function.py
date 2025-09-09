import json
import requests
import os

# Edamam API credentials
APP_ID = "d31711c1"  # Replace with your app_id
APP_KEY = "915f5e5c691acffbfd0d00a93a623c40"  # Replace with your app_key
API_URL = "https://api.edamam.com/api/nutrition-details"

def lambda_handler(event, context):
    try:
        # Ensure the event contains the body
        if "body" not in event:
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "Missing recipe data in request body"})
            }

        # Parse the JSON body
        body = json.loads(event["body"])
        title = body.get("title")
        ingr = body.get("ingr")
        yield_value = body.get("yield", 1)  # Default yield to 1 if not provided

        # Validate the payload structure
        if not title or not ingr:
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "Invalid payload: 'title' and 'ingr' are required"})
            }

        # Prepare the recipe data for Edamam API
        recipe_data = {
            "title": title,
            "ingr": ingr,
            "yield": yield_value
        }

        # Headers for the Edamam API request
        headers = {
            "Content-Type": "application/json"
        }

        # Query parameters for Edamam API
        params = {
            "app_id": APP_ID,
            "app_key": APP_KEY,
        }

        # Make the POST request to the Edamam Nutrition Analysis API
        response = requests.post(API_URL, headers=headers, params=params, json=recipe_data)

        # Handle the Edamam API response
        if response.status_code == 200:
            edamam_response = response.json()

            # Extract the most important information
            nutrition_summary = {
                "total_calories": edamam_response.get("calories", "N/A"),
                "protein": edamam_response.get("totalNutrients", {}).get("PROCNT", {}).get("quantity", "N/A"),
                "protein_unit": edamam_response.get("totalNutrients", {}).get("PROCNT", {}).get("unit", ""),
                "total_fat": edamam_response.get("totalNutrients", {}).get("FAT", {}).get("quantity", "N/A"),
                "fat_unit": edamam_response.get("totalNutrients", {}).get("FAT", {}).get("unit", ""),
                "total_carbohydrates": edamam_response.get("totalNutrients", {}).get("CHOCDF", {}).get("quantity", "N/A"),
                "carbohydrates_unit": edamam_response.get("totalNutrients", {}).get("CHOCDF", {}).get("unit", "")
            }

            return {
                "statusCode": 200,
                "body": json.dumps({
                    "message": "Nutrition analysis successful",
                    "nutrition_summary": nutrition_summary
                })
            }
        else:
            # Return the error from Edamam API
            if "statusCode"  == 555:
                return{
                "statusCode": response.status_code,
                "text":  "Not able to provide Nutritional Information, try regenerating!"
                }

            return {
                "statusCode": response.status_code,
                "body": json.dumps({
                    "error": f"Edamam API Error: {response.text}"
                })
            }

    except Exception as e:
        # Handle any unexpected errors
        return {
            "statusCode": 500,
            "body": json.dumps({"error": f"Lambda function error: {str(e)}"})
        }