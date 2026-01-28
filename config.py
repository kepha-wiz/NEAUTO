import os

class Config:
    # Secret key for session management
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'keron-motors-secret-key-cks-tech'
    
    # SQLite Database path
    SQLALCHEMY_DATABASE_URI = 'sqlite:///keron_motors.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # --- AIRTEL MONEY INTEGRATION CREDENTIALS ---
    # From your Airtel Dashboard
    AIRTEL_MERCHANT_CODE = 'WLG213L0'
    AIRTEL_PIN = 'YOUR_AIRTEL_PIN' # You need to set this in Security -> Config
    AIRTEL_API_KEY = 'YOUR_AIRTEL_API_KEY' # You need to generate this in Security
    
    # IMPORTANT: Your ngrok URL to receive callbacks
    AIRTEL_CALLBACK_URL = 'https://romaine-spongy-kaitlin.ngrok-free.dev/airtel/callback'