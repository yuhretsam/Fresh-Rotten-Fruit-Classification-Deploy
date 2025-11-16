from pymongo.mongo_client import MongoClient
from dotenv import load_dotenv
import os
import urllib.parse
import requests


load_dotenv()


try:
    external_ip = requests.get('https://api.ipify.org').text
    print(f"DEBUG - Server external IP: {external_ip}")
    print(f"You may need to add this IP to MongoDB Atlas Network Access.")
except Exception as e:
    print(f"Could not determine external IP: {e}")


password = os.getenv('ATLAS_PASS')
if password:
    encoded_password = urllib.parse.quote_plus(password)
    print("Password from .env file loaded successfully")
else:
    encoded_password = ''
    print("WARNING: ATLAS_PASS environment variable not set")


client = None
db_available = False

try:

    print("Trying MongoDB connection for Lightning AI environment...")
    

    uri = f"mongodb+srv://Mzei:{encoded_password}@dat.d5dxs.mongodb.net/?retryWrites=true&w=majority"
    print(f"Using connection string: mongodb+srv://Mzei:****@dat.d5dxs.mongodb.net/?retryWrites=true&w=majority")
    

    client = MongoClient(uri)
    

    client.admin.command('ping')
    print("Pinged your deployment. You successfully connected to MongoDB!")
    

    test_db = client.list_database_names()
    print(f"Available databases: {test_db}")
    

    test_db = client.test
    test_collection = test_db.test_collection
    test_doc = {"test": "connection", "source": "lightning_ai"}
    test_result = test_collection.insert_one(test_doc)
    print(f"Insert test document success: {test_result.acknowledged}")
    

    test_collection.delete_one({"_id": test_result.inserted_id})
    
    db_available = True
except Exception as e:
    print(f"MongoDB connection failed: {e}")
    print(f"Error type: {type(e).__name__}")
    print("IMPORTANT: Make sure to add your Lightning AI IP to MongoDB Atlas Network Access!")
    print("Using memory storage fallback instead of MongoDB")
    client = None
    db_available = False