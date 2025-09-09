# README: NutritionApp Client Application

## Overview
This application processes an image to recognize items, generates a recipe from the identified ingredients, and provides nutritional information. It communicates with a set of AWS Lambda functions via API Gateway. All Client-side files contained within "final-client" folder

---

## Prerequisites
1. **Python Installation**: Ensure Python 3.x is installed on your machine.
2. **Required Packages**: Install the following Python packages:
   - `requests`
   - `configparser`
   - `logging`

   You can install them using:
   ```bash
   pip install requests configparser
   ```

3. **Image File**: Have the image file in the same "final-client" directory ready for processing.

---

## Setup Instructions
1. **Verify Config File**:
   Ensure `nutritionapp-client-config.ini` exists in the same directory as `main.py` or provide the file path when prompted.

2. **Check Dependencies**:
   Make sure all required packages are installed (see Prerequisites).

---

## Running the Application
1. Open a terminal in the "final-client" directory containing `main.py`.
2. Run the application:
   ```bash
   python3 main.py
   ```

3. Follow the prompts:
   - **Command Options**:
   0 => end
   1 => upload ingredients
   2 => generate recipes & nutrition info
   3 => users
   4 => jobs
   5 => reset

---