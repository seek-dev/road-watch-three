
from flask import app, jsonify, render_template, request, redirect, session, url_for, flash,Response, stream_with_context
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from requests import get
from supabase_auth import User, datetime
from supabase_auth import User
import requests



import uuid
import secrets
import string
from werkzeug.security import generate_password_hash

from emaill import send_brgy_credentials_email
import supabase_connection

def register_routes(supabase_connection, app):
    
    @app.route('/create_barangay_account', methods=['POST'])
    def create_barangay_account():
        try:
            data = request.json
            barangay_name = data.get('barangay_name')
            target_notification_email = data.get('email') # Used for the alert/confirmation

            # 1. Generate formatted Login Email
            clean_name = barangay_name.lower().replace(" ", "-")
            login_email = f"brgy-{clean_name}@defaultmail.roadwatch"

            # 2. Generate Unique 8-character User ID (following your logic)
            is_taken = True
            new_uid = ""
            while is_taken:
                prepare_uid = str(uuid.uuid4())[:8]
                check_id = supabase_connection.table("users_info").select("user_id").eq("user_id", prepare_uid).execute()
                if not check_id.data:
                    new_uid = prepare_uid
                    is_taken = False

            # 3. Generate a readable but secure password (e.g., Brgy-4A29)
            # Easy to type but not a standard dictionary word
            random_suffix = ''.join(secrets.choice(string.ascii_uppercase + string.digits) for i in range(4))
            raw_password = f"Brgy-{random_suffix}"
            
            hashed_password = generate_password_hash(
                raw_password,
                method="scrypt",
                salt_length=16,
            )

            # 4. Insert into login_credentials (The Login Account)
            supabase_connection.table("login_credentials").insert({
                "user_id": new_uid,
                "email": login_email,
                "password": hashed_password,
            }).execute()

            # 5. Insert into validated_email (Set to Valid immediately)
            supabase_connection.table("validated_email").insert({
                "user_id": new_uid,
                "email": login_email,
                "valid": "valid", # Pre-validated
            }).execute()

            # 6. Insert into users_info
            supabase_connection.table("users_info").insert({
                "user_id": new_uid,
                "first_name": barangay_name, # Temporary placeholder
                "last_name": "Admin",
                "role": "Admin",              # Role set to Admin
                "status": "Active",
                "email": login_email,
                "is_need_update": True        # Flag for first-time profile setup
            }).execute()
            supabase_connection.table("admin_address").insert({
                "admin_id": new_uid,
                "barangay": barangay_name,
                "city": "Taguig",
            }).execute()
            
            supabase_connection.table("admin_info").insert({
                "user_id": new_uid,
                "created_by_user_id" : session.get('user_id'),
                "admin_level": "Barangay Admin",
                "can_suspend": True,
                "can_assign_task": True,
                "can_manage_report": True,
                "can_approve_field_officer": True,
                "can_share_registration_link": True,
                "can_create_co_admin": True,
                
            }).execute()
            
            email_sent = send_brgy_credentials_email(
                target_notification_email, 
                barangay_name, 
                login_email, 
                raw_password
            )

            if not email_sent:
                print("⚠️ Database updated, but email failed to send.")

            return jsonify({
                "status": "success",
                "message": f"Account created for {barangay_name}.",
                "generated_email": login_email,
                "temp_pass": raw_password
            })

        except Exception as e:
            print(f"❌ Error creating barangay account: {e}")
            return jsonify({"status": "error", "message": str(e)}), 500
        
    @app.route('/get_barangay_directory')
    def get_barangay_directory():
        print("Fetching barangay directory...")
        try:
            response = supabase_connection.table("barangay_list").select("*").order("barangay").execute()
            return jsonify(response.data)
        except Exception as e:
            print(f"Error: {e}")
            return jsonify([]), 500
        
    @app.route('/proxy-image')
    def proxy_image():
        url = request.args.get('url')
        if not url:
            return "No URL provided", 400
            
        # Fetch the image from the Taguig server
        resp = requests.get(url, stream=True)
        
        # Send the image back to your frontend
        return Response(
            stream_with_context(resp.iter_content(chunk_size=1024)),
            content_type=resp.headers['Content-Type']
        )
            
