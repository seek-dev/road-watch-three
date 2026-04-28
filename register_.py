from flask import Flask, render_template, request, redirect, url_for, session, flash
import supabase

def register_routes(supabase, app):
    import uuid
    from werkzeug.security import generate_password_hash
    def insert(data):
        try:
            # 0. UNIQUE EMAIL RULE
            # Check if the email is already registered before doing anything else
            email_check = supabase.table("login_credentials") \
                .select("user_id") \
                .eq("email", data['email']) \
                .execute()
            
            if email_check.data:
                print(f"⚠️ Registration denied: {data['email']} is already in use.")
                return "EMAIL_EXISTS" # Returning a specific string helps your Flask route give a better error message

            # 1. UNIQUE ID GENERATION
            is_taken = True
            new_uid = ""
            while is_taken:
                prepare_uid = str(uuid.uuid4())[:8]
                check_id = supabase.table("users_info").select("user_id").eq("user_id", prepare_uid).execute()
                if not check_id.data:
                    new_uid = prepare_uid
                    is_taken = False

            # 2. PASSWORD HASHING
            hashed_password = generate_password_hash(
                data['password'], 
                method='scrypt', 
                salt_length=16
            )

            # 3. DATABASE INSERTS (Transaction order)
            # Step A: Login Credentials
            login_data = {
                "user_id": new_uid,
                "email": data['email'],
                "password": hashed_password 
            }
            supabase.table("login_credentials").insert(login_data).execute()

            # Step B: Validated Email record
            supabase.table("validated_email").insert({
                "user_id": new_uid,
                "email": data['email'],
                "valid": "valid"
            }).execute()

            # Step C: Profile Info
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

