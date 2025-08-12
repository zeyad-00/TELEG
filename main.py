import os
import json
import boto3
import requests
from flask import Flask, request
from dotenv import load_dotenv
from prompt import SYSTEM_PROMPT
from sheets_helper import log_lead_to_sheet
from datetime import datetime
from flask import Flask, request, jsonify
import re
import psycopg2

load_dotenv()
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
REGION_NAME = os.getenv("REGION_NAME", "us-east-1")
AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
TELEGRAM_API = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"

DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")

app = Flask(__name__)
user_data_store = {}  # to keep track of leads

@app.route("/", methods=["GET"])
def home():
    return "🟢 Niva is running."

def send_to_claude(message):
    try:
        bedrock = boto3.client(
            service_name='bedrock-runtime',
            region_name=REGION_NAME,
            aws_access_key_id=AWS_ACCESS_KEY_ID,
            aws_secret_access_key=AWS_SECRET_ACCESS_KEY
        )

        body = {
            "messages": [
                {"role": "user", "content": f"{SYSTEM_PROMPT}\n\nUser: {message}"}
            ],
            "max_tokens": 500,
            "temperature": 0.7,
            "anthropic_version": "bedrock-2023-05-31"
        }

        response = bedrock.invoke_model(
            modelId="anthropic.claude-3-sonnet-20240229-v1:0",
            body=json.dumps(body),
            accept="application/json",
            contentType="application/json"
        )

        result = json.loads(response['body'].read())
        return result["content"][0]["text"]

    except Exception as e:
        print("Claude error:", e)
        return "حصل خطأ في الاتصال بـ Niva، جرّب تاني بعد شوية 🙏"

def reply(chat_id, text):
    if not isinstance(text, str):
        text = str(text)
    requests.post(f"{TELEGRAM_API}/sendMessage", json={
        "chat_id": chat_id,
        "text": text
    })

def extract_phone(text):
    match = re.search(r"\+?\d{10,15}", text)
    return match.group(0) if match else None

def extract_email(text):
    match = re.search(r"[\w\.-]+@[\w\.-]+", text)
    return match.group(0) if match else None

def get_db_connection():
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD
    )

@app.route("/send-message", methods=["POST"])
def send_message():
    try:
        data = request.json

        # TELEGRAM_TOKEN = data.get("TELEGRAM_TOKEN")
        agent_id = data.get("agent_id")

        # ❗ تحقق إن الـ agent_id موجود
        if not agent_id:
            return jsonify({"error": "agent_id is required"}), 400

        # 🔁 جلب بيانات الوكيل من قاعدة البيانات
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
    SELECT llm_model, temperature , role, background_info, additional_info, agent_name 
    FROM agents 
    WHERE agent_id = %s
""", (agent_id,))
        row = cursor.fetchone()
        conn.close()

        if not row:
            return jsonify({"error": "Agent not found"}), 404

        llm, temp, role, background_info, additional_info, agent_name = row

        # 📦 بناء البرومبت
        prompt = f"Role: {role}\nBackground Info: {background_info}\nAdditional Info: {additional_info}\nAgent: {agent_name}"

        # 🧠 إرسال للـ LLM
        if llm.lower() == "claude":
            response = send_to_claude(prompt)
        else:
            response = "Unsupported LLM type."

        return jsonify({"response": response})

    except Exception as e:
        print("❌ حصل خطأ:", e)
        return jsonify({"error": str(e)}), 500




@app.route("/webhook", methods=["POST"])
def webhook():
    print("📥 Webhook HIT")
    try:
        data = request.json
        print("📦 Full payload:", json.dumps(data, indent=2, ensure_ascii=False))

        message = data.get("message") or data.get("edited_message") or {}
        chat_id = message.get("chat", {}).get("id")
        user_id = message.get("from", {}).get("id")
        text = message.get("text", '')

        print(f"💬 chat_id={chat_id} | user_id={user_id} | text={text}")

    except Exception as e:
        print("Error in webhook:", e)
        return 'error'


    # Send user message to Claude (بدلاً من Gemini)
    ai_response = send_to_claude(text)
    reply(chat_id, ai_response)

    # Initialize user data if it doesn't exist
    if user_id not in user_data_store:
        user_data_store[user_id] = {
            "User Name": None,
            "Phone Number": None,
            "Email": None,
            "Inquiry": "",
            "Timestamp": None
        }

    lead = user_data_store[user_id]

    # Extract and store phone number
    if lead["Phone Number"] is None:
        phone = extract_phone(text)
        if phone:
            lead["Phone Number"] = phone

    # Extract and store email
    if lead["Email"] is None:
        email = extract_email(text)
        if email:
            lead["Email"] = email

    # Store name if available
    if lead["User Name"] is None:
        name = message.get("from", {}).get("first_name", "")
        if name:
            lead["User Name"] = name

    # Ensure Inquiry is initialized as a string
    if lead["Inquiry"] is None:
        lead["Inquiry"] = ""  # Initialize it as an empty string if None

    # Append inquiry text
    lead["Inquiry"] += f" {text}"

    # Ensure Timestamp is initialized
    if lead["Timestamp"] is None:
        lead["Timestamp"] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    # When all info is ready, log once
    if lead["Phone Number"] and lead["Email"] and lead["User Name"]:
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        log_lead_to_sheet(
            user_name=lead["User Name"],
            phone_number=lead["Phone Number"],
            email=lead["Email"],
            inquiry=lead["Inquiry"].strip(),
            timestamp=timestamp
        )
        del user_data_store[user_id]  # Clean up after logging the lead

    return 'ok'

if __name__ == "__main__":
    print("🚀 Flask is running on http://localhost:5000")
    app.run(host="0.0.0.0", port=5000)