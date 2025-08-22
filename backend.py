import uvicorn
from fastapi import FastAPI, Request,HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field,  EmailStr
from typing import List
from pymongo import MongoClient
from dotenv import load_dotenv

import redis
import os
import json
import requests

app = FastAPI()
load_dotenv()

mongoDb = os.getenv("MONGODB")
databaseName = os.getenv("DATABASE_NAME")
r = redis.Redis(host='localhost', port=6379, decode_responses=True)
clientId = "367573391946-pe1fb3vilappdstvf0qhunopibtl85a6.apps.googleusercontent.com"

client = MongoClient(mongoDb)
db = client[databaseName]
security = HTTPBearer()

class Email(BaseModel):
   recieve: EmailStr
   forwardTo: EmailStr

class FCMapping(BaseModel):
   email: EmailStr
   FCMToken: str = Field(..., min_length=10)

from fastapi import HTTPException, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import requests

# security = HTTPBearer()

def verify_google_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    print(token, "credentials")

    try:
        response = requests.get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {token}"}
        )

        data = response.json()
        print(data)

        if response.status_code != 200:
            raise HTTPException(status_code=401, detail="Invalid Google token")

        if data.get("email_verified"):
            return data
        else:
            raise HTTPException(status_code=401, detail="Email not verified")

    except Exception as e:
        print("Exception:", e)
        raise HTTPException(status_code=401, detail="Token verification failed")


def dummyFunc():
   print("dummy")

@app.get('/')
def index(verify: dict = Depends(verify_google_token)):
   mongoDb = os.getenv("MONGODB")
   databaseName = os.getenv("DATABASE_NAME")
   return {mongoDb, databaseName}

@app.get('/debug')
def task(request : Request):
   auth_header = request.headers.get("authorization")
   print("Authorization header:", auth_header)
   return {"authorization": auth_header}

@app.post("/set-autoDispatch")
def index(data: Email):
   try:
      collection = db['forwardMail']
      collection.insert_one({"sender":data.recieve, "forwardTo":data.forwardTo})
      return data
   except Exception as error:
      raise HTTPException(status_code=500, detail=error)
   
@app.post("/register-mobileDevice")
def index(data:FCMapping):
    try:
        collection = db['mobileDeviceConfig']
        webhookurl = "http://localhost:8080/web-hook/FCM"
        payload = {"email": data.email,"fcmtoken": data.FCMToken}
        collection.insert_one({"email":data.email, "FCMToken":data.FCMToken})
        response = requests.post(webhookurl, json=payload)
        if response.status_code != 200:
            print("Warning: Webhook failed:", response.text)

        return {"message": "Device registered successfully"}
    except Exception as error:
       raise HTTPException(status_code=500, detail=error)

@app.post("/postMark-webhook")
async def index(request: Request):
   try:
      data = await request.json()
      collection = db['postmarkParsedResponses']
      collection.insert_one(data)
   except Exception as error:
     raise HTTPException(status_code=500, detail=error)

@app.post("/test-redis")
def func(data:Email, verify: dict = Depends(verify_google_token)):
   try:
      existing = r.hget('user-session:124','data')
      device_list = json.loads(existing) if existing else []
      device_list.append({"sender": data.recieve,"forwardTo": data.forwardTo})
      r.hset('user-session:124', 'data', json.dumps(device_list))
   except Exception as error:
      raise HTTPException(status_code=500, detail=error)

@app.get("/get-redis")
def func():
   print(json.loads(r.hget("user-session:124", "data")))
   return json.loads(r.hget("user-session:124", "data"))


if __name__ == "__main__":
   uvicorn.run("backend:app", host="127.0.0.1", port=8000, reload=True)