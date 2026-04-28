
from supabase import create_client, Client

SUPABASE_URL = "https://qgxsbmxetifpkdhhzbsa.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InFneHNibXhldGlmcGtkaGh6YnNhIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzU0MDQ3MTYsImV4cCI6MjA5MDk4MDcxNn0.oSl0vhawYmYp7VZCIc7I6WfP5GQbu2ehGO97xg-3GpA" 

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

import uuid
from werkzeug.security import generate_password_hash
def insert(data):
    try:

        email_check = supabase.table("login_credentials") \
            .select("user_id") \
            .eq("email", data['email']) \
            .execute()
        
        if email_check.data:
            print(f"⚠️ Registration denied: {data['email']} is already in use.")
            return "EMAIL_EXISTS" 

        is_taken = True
        new_uid = ""
        while is_taken:
            prepare_uid = str(uuid.uuid4())[:8]
            check_id = supabase.table("users_info").select("user_id").eq("user_id", prepare_uid).execute()
            if not check_id.data:
                new_uid = prepare_uid
                is_taken = False


        hashed_password = generate_password_hash(
            data['password'], 
            method='scrypt', 
            salt_length=16
        )

        login_data = {
            "user_id": new_uid,
            "email": data['email'],
            "password": hashed_password 
        }
        supabase.table("login_credentials").insert(login_data).execute()

        supabase.table("validated_email").insert({
            "user_id": new_uid,
            "email": data['email'],
            "valid": "valid"
        }).execute()

        data_to_insert = {
            "user_id": new_uid,
            "last_name": data['last_name'],
            "first_name": data['first_name'],
            "middle_name": data.get('middle_name', ""),
            "suffix": data.get('suffix', "N/A"),
            "role": "Citizen",
            "status": "Pending"
        }
        supabase.table("users_info").insert(data_to_insert).execute()

        print(f"✅ Securely registered {new_uid}")
        return True

    except Exception as e:
        print(f"❌ Registration Error: {e}")
        return False
    
from datetime import datetime

def insert_report(data, photos_to_save):
    try:
 
        report_data = {
            "report_id": data['report_id'],
            "user_id": data['user_id'],
            "type": data.get('type', 'Road Hazard'),
            "title": data.get('title'),
            "description": data.get('description'),
            "status": "Pending",
            "landmark": data.get('landmark', 'N/A'),
            "street": data.get('street'),
            "barangay": data.get('barangay'),
            "city": data.get('city', 'Taguig City'),
            "latitude": str(data.get('latitude')),
            "longitude": str(data.get('longitude')),
            "submitted_at": datetime.now().isoformat(), 
            "vouch_count": 0,
            "severity": int(data.get('severity', 1)) if str(data.get('severity')).isdigit() else 1
        }
        
        supabase.table("reports").insert(report_data).execute()

        if photos_to_save:
            supabase.table("photo_path_report").insert(photos_to_save).execute()

        print(f"✅ Report {data['report_id']} successfully synced to Supabase.")
        return True

    except Exception as e:
        print(f"❌ Supabase Report Error: {e}")
        return False
    
    