import uuid

from flask import app, render_template, request, redirect, url_for, flash, jsonify
from itsdangerous import URLSafeTimedSerializer
from werkzeug.security import generate_password_hash

from emaill import send_confirmation_email


def insert(supabase_client, data, secret_key):
    try:
        email_check = supabase_client.table("login_credentials") \
            .select("user_id") \
            .eq("email", data["email"]) \
            .execute()

        if email_check.data:
            print(f"⚠️ Registration denied: {data['email']} is already in use.")
            return "EMAIL_EXISTS"

        is_taken = True
        new_uid = ""
        while is_taken:
            prepare_uid = str(uuid.uuid4())[:8]
            check_id = supabase_client.table("users_info").select("user_id").eq("user_id", prepare_uid).execute()
            if not check_id.data:
                new_uid = prepare_uid
                is_taken = False

        serializer = URLSafeTimedSerializer(secret_key)
        confirmation_token = serializer.dumps(
            {"user_id": new_uid, "email": data["email"]},
            salt="email-confirmation",
        )

        hashed_password = generate_password_hash(
            data["password"],
            method="scrypt",
            salt_length=16,
        )

        supabase_client.table("login_credentials").insert({
            "user_id": new_uid,
            "email": data["email"],
            "password": hashed_password,
        }).execute()

        supabase_client.table("validated_email").insert({
            "user_id": new_uid,
            "email": data["email"],
            "valid": "Not Validated",
        }).execute()

        supabase_client.table("users_info").insert({
            "user_id": new_uid,
            "last_name": data["last_name"],
            "first_name": data["first_name"],
            "middle_name": data.get("middle_name", ""),
            "suffix": data.get("suffix"),
            "role": "Citizen",
            "status": "Pending",
            "email": data["email"]
        }).execute()

        email_sent = send_confirmation_email(data["email"], confirmation_token)
        if not email_sent:
            return "EMAIL_SEND_FAILED"

        print(f"✅ Securely registered {new_uid}")
        return True

    except Exception as e:
        print(f"❌ Registration Error: {e}")
        return False

def insert_new_fo(supabase_client, data, secret_key):
    print("fo")
    try:
        
        email_check = supabase_client.table("login_credentials") \
            .select("user_id") \
            .eq("email", data["email"]) \
            .execute()

        if email_check.data:
            print(f"⚠️ Registration denied: {data['email']} is already in use.")
            return "EMAIL_EXISTS"

        is_taken = True
        new_uid = ""
        while is_taken:
            prepare_uid = f"#FO-{str(uuid.uuid4())[:8]}"
            check_id = supabase_client.table("users_info").select("user_id").eq("user_id", prepare_uid).execute()
            if not check_id.data:
                new_uid = prepare_uid
                is_taken = False

        serializer = URLSafeTimedSerializer(secret_key)
        confirmation_token = serializer.dumps(
            {"user_id": new_uid, "email": data["email"]},
            salt="email-confirmation",
        )

        hashed_password = generate_password_hash(
            data["password"],
            method="scrypt",
            salt_length=16,
        )

        supabase_client.table("login_credentials").insert({
            "user_id": new_uid,
            "email": data["email"],
            "password": hashed_password,
        }).execute()

        supabase_client.table("validated_email").insert({
            "user_id": new_uid,
            "email": data["email"],
            "valid": "Not Validated",
        }).execute()

        supabase_client.table("users_info").insert({
            "user_id": new_uid,
            "last_name": data["last_name"],
            "first_name": data["first_name"],
            "middle_name": data.get("middle_name", ""),
            "suffix": data.get("suffix"),
            "role": "Field Officer",
            "status": "Pending",
            "email": data["email"]
        }).execute()
        
        admin_data = supabase_client.table("admin_address").select("*").eq("admin_id", data["invited_by_user_id"]).single().execute()
        
        supabase_client.table("field_officer_info").insert({
            "user_id" : new_uid,
            "invited_by_user_id" : data["invited_by_user_id"],
            "barangay" : admin_data.data["barangay"]
        }).execute()

        email_sent = send_confirmation_email(data["email"], confirmation_token)
        if not email_sent:
            return "EMAIL_SEND_FAILED"

        print(f"✅ Securely registered {new_uid}")
        return True

    except Exception as e:
        print(f"❌ Registration Error: {e}")
        return False


def register_registration_routes(supabase_connection, app):
    @app.route('/register', methods=['GET', 'POST'])
    def register():
        if request.method == 'POST':
            data = {
            "first_name": request.form.get('firstName'),
            "last_name": request.form.get('lastName'),
            "middle_name": request.form.get('middleName'),
            "suffix": request.form.get('suffix'),
            "email": request.form.get('email'),
            "password": request.form.get('password'),
            "role": request.form.get('role')
        }

            if data["role"] == "Field Officer":
                print(data["first_name"])
                data["invited_by_user_id"] = request.form.get('invited_by') 
                result = insert_new_fo(supabase_connection, data, app.secret_key)

            else: 
                
                result = insert(supabase_connection, data, app.secret_key)
            
            if result == "EMAIL_EXISTS":
                flash("Email is already registered.")
                return redirect(url_for('register'))

            if not result:
                flash("Registration failed. Please try again.")
                return redirect(url_for('register'))

            if result == "EMAIL_SEND_FAILED":
                flash("Account created, but confirmation email failed to send.")
                return redirect(url_for('login'))

            flash("Registration successful. Please check your email to confirm your account.")
            return redirect(url_for('login'))

        return render_template('register.html')

    @app.route('/check-email')
    def check_email():
        email = request.args.get('email', '').strip()
        if not email:
            return jsonify({"exists": False})

        email_check = supabase_connection.table("login_credentials") \
            .select("user_id") \
            .eq("email", email) \
            .execute()

        return jsonify({"exists": bool(email_check.data)})
    
    def get_logo_regis(admin_id):
        brgy = supabase_connection.table("admin_address") \
            .select("barangay") \
            .eq("admin_id", admin_id) \
            .execute()
            
        brgy_name = brgy.data[0]['barangay'] if brgy.data else "Unknown"
        
        brgy_logo_raw = supabase_connection.table("barangay_list") \
            .select("photo_path") \
            .eq("barangay", brgy_name) \
            .execute()
            
        brgy_logo_source = brgy_logo_raw.data[0]['photo_path'] if brgy_logo_raw.data else "No picture"
        
        return(brgy_logo_source)

        
       
        
    @app.route('/field_officer/registration/<admin_id>' )
    def field_office_registration(admin_id):
        logo_source = get_logo_regis(admin_id)
        
        try:
            check_admin = supabase_connection.table("admin_info") \
                .select("can_share_registration_link") \
                .eq("user_id", admin_id) \
                .maybe_single() \
                .execute()

            if not check_admin or not check_admin.data:
                return "Invalid or unauthorized Admin ID", 400
            
            if not check_admin.data.get('can_share_registration_link'):
                return "This registration link is currently disabled by the administrator.", 403

            
            return render_template('field_officer_registration.html', 
                                   admin_id= admin_id,
                                   logo_source = logo_source
                                   
                                   )

        except Exception as e:
            return f"Server Error: {str(e)}", 500