import uuid
from flask import app, render_template, request, redirect, url_for, session, flash, jsonify
import supabase
from werkzeug.security import check_password_hash

def register_login_routes(supabase_connection, app):
    
    def get_or_refresh_profile_info(user_id):
        cached = session.get('profile_info')
        if cached and cached.get('user_id') == user_id:
            return cached

        result = supabase_connection.table("users_info") \
            .select("*") \
            .eq("user_id", user_id) \
            .single() \
            .execute()

        if result.data:
            session['profile_info'] = result.data
            return result.data
        return None
    
    def get_brgy():
        reponse_brgy_pos = supabase_connection.table("admin_info").select("admin_level").eq("user_id", session.get('user_id')).single().execute()
        admin_level = reponse_brgy_pos.data.get('admin_level') if reponse_brgy_pos.data else None
        
        session['admin_level'] = admin_level
        
        response_brgy = supabase_connection.table("admin_address").select("barangay").eq("admin_id", session.get('user_id')).single().execute()
        
        brgy = response_brgy.data.get('barangay') if response_brgy.data else "Unknown"
        print(f"Brgy: {brgy}")
        session['brgy'] = brgy

    @app.route('/login/google')
    def login_google():
        scheme = "https" if "ngrok" in request.host else "http"
        callback_url = f"{scheme}://{request.host}/callback"
        res = supabase_connection.auth.sign_in_with_oauth({
            "provider": "google",
            "options": {
                "redirectTo": callback_url,
                "queryParams": {"access_type": "offline", "prompt": "consent"},
            },
        })
        return redirect(res.url)

    @app.route('/callback')
    def auth_callback():
        
        code = request.args.get("code")
        if not code:
            return redirect(url_for('login'))

        try:
            res = supabase_connection.auth.exchange_code_for_session({"auth_code": code})
            user = res.user

            # Check if user exists in credentials
            check_user = supabase_connection.table("login_credentials") \
                .select("user_id, password") \
                .eq("email", user.email) \
                .execute()

            if not check_user.data:
                # --- NEW REGISTRATION FLOW ---
                new_uid = str(uuid.uuid4())[:8]
                full_name = user.user_metadata.get("full_name", "Google User")
                parts = full_name.split()
                
                # 4-part name parsing
                f_name = parts[0] if len(parts) > 0 else "User"
                l_name = parts[-1] if len(parts) > 1 else ""
                m_name = parts[1] if len(parts) > 2 else ""

                # 1. Credentials
                supabase_connection.table("login_credentials").insert({
                    "user_id": new_uid,
                    "email": user.email,
                    "password": "OAUTH_USER_EXTERNAL",
                }).execute()

                # 2. Validation
                supabase_connection.table("validated_email").insert({
                    "user_id": new_uid,
                    "email": user.email,
                    "valid": "valid",
                }).execute()

                supabase_connection.table("users_info").insert({
                    "user_id": new_uid,
                    "email": user.email,
                    "first_name": f_name,
                    "middle_name": m_name,
                    "last_name": l_name,
                    "suffix": "N/A",
                    "role": "Citizen",
                    "status": "Active",
                }).execute()

                user_id, first_name, role = new_uid, f_name, "Citizen"
            else:
                # --- LOGIN GATE: Ensure they aren't a manual user ---
                existing_creds = check_user.data[0]
                if existing_creds.get('password') != "OAUTH_USER_EXTERNAL":
                    flash("This email is registered with a password. Please log in manually.")
                    return redirect(url_for('login'))

                user_id = existing_creds['user_id']
                profile = get_or_refresh_profile_info(user_id)
                first_name = profile.get('first_name', 'User') if profile else "User"
                role = profile.get('role', 'Citizen') if profile else "Citizen"

            session.clear()
            session['user_id'] = user_id
            session['first_name'] = first_name
            session['role'] = role
            return redirect(url_for('googleSuccess'))

        except Exception as e:
            print(f"❌ OAuth Callback Error: {e}")
            flash("Authentication failed. Please try again.")
            return redirect(url_for('login'))

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            email = request.form.get('email', '').strip()
            password = request.form.get('password', '')

            try:
                res = supabase_connection.table("login_credentials") \
                    .select("user_id, password") \
                    .eq("email", email) \
                    .execute()

                if not res.data:
                    flash("Invalid email or password.")
                    return redirect(url_for('login'))

                user_rec = res.data[0]
                user_id = user_rec['user_id']
                stored_pw = user_rec.get('password')

                # --- LOGIN GATE: Ensure they aren't a Google user ---
                if stored_pw == "OAUTH_USER_EXTERNAL":
                    flash("This account uses Google Sign-In. Please click the Google button.")
                    return redirect(url_for('login'))

                valid = False
                try:
                    valid = check_password_hash(stored_pw, password)
                except Exception:
                    valid = (stored_pw == password)

                if not valid:
                    flash("Wrong password.")
                    return redirect(url_for('login'))

                v_res = supabase_connection.table("validated_email") \
                    .select("valid").eq("user_id", user_id).single().execute()
                
                if not v_res.data or v_res.data.get('valid', '').lower() != 'valid':
                    flash("Please validate your email first.")
                    return redirect(url_for('login'))

                profile = get_or_refresh_profile_info(user_id)
                
                session.clear()
                session['user_id'] = user_id
                session['first_name'] = profile.get('first_name', 'User') if profile else "User"
                session['role'] = profile.get('role', 'Citizen') if profile else "Citizen"
                session['status'] = profile.get('status')
                

                if session['role'] == "Citizen":
                    return redirect(url_for('citizen_dashboard'))
                elif session['role'] == "Field Officer":
                    if session['status'] == "Active":
                        return redirect(url_for('field_officer_dashboard'))
                    else:
                        return redirect(url_for('login'))
                elif session['role'] == "Admin":
                    return redirect(url_for('check_admin'))
            except Exception as e:
                print(f"❌ Login Error: {e}")
                flash("A system error occurred.")
                return redirect(url_for('login'))

        return render_template('login.html')

    @app.route('/dashboard/citizen')
    def citizen_dashboard():
        if session.get('role') == "Field Officer":
            return redirect(url_for('field_officer_dashboard'))
        
        if session.get('role') == "Admin":
            return ("Admin")
        
        user_id = session.get('user_id')
        print(user_id)
        if not user_id:
            return redirect(url_for('login'))
        
        # 1. Fetch notifications where target matches the user_id
        try:
            notif_response = supabase_connection.table("notifications") \
                .select("*") \
                .eq("target", user_id) \
                .order("id", desc=True) \
                .execute()
            notifications = notif_response.data if notif_response.data else []
        except Exception as e:
            print(f"Error fetching notifications: {e}")
            notifications = []

        # 2. Get existing profile info
        profile_info = get_or_refresh_profile_info(user_id)
        
        # 3. Pass notifications to the template
        return render_template(
            'citizen_dashboard.html', 
            user_id=user_id, 
            profile_info=profile_info, 
            notifications=notifications
        )
        
    @app.route('/googleSuccess')
    def googleSuccess():
        return redirect(url_for('citizen_dashboard'))

    @app.route('/api/users-info', methods=['GET'])
    def users_info_api():
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({"error": "Unauthorized"}), 401
        profile = get_or_refresh_profile_info(user_id)
        return jsonify(profile) if profile else (jsonify({"error": "Not Found"}), 404)
    
    @app.route('/dashboard/field-officer')
    def field_officer_dashboard():
        user_id = session.get('user_id')
        
        try:
            notif_response = supabase_connection.table("notifications") \
                .select("*") \
                .eq("target", user_id) \
                .order("id", desc=True) \
                .execute()
            notifications = notif_response.data if notif_response.data else []
        except Exception as e:
            print(f"Error fetching notifications: {e}")
            notifications = []

        profile_info = get_or_refresh_profile_info(user_id)
        
        if session.get('role') != "Field Officer":
            return redirect(url_for('login'))
        else:
            return render_template('field_officer.html', 
            user_id=user_id, 
            profile_info=profile_info, 
            notifications=notifications
        )
        
    @app.route('/check_admin')
    def check_admin():
        user_id = session.get('user_id')
        
        profile = get_or_refresh_profile_info(user_id)

        is_need_update = profile.get('is_need_update')
        print("Admin need update?", is_need_update)
        
        
        if session.get('role') != "Admin":
            return redirect(url_for('login'))
        
        else:
            try:
                # 2. Second Gate: Check 'admin_info' table for 'admin_level'
                admin_check = supabase_connection.table("admin_info") \
                    .select("admin_level") \
                    .eq("user_id", user_id) \
                    .single() \
                    .execute()

                if not admin_check.data:
                    flash("Admin record not found.")
                    return redirect(url_for('login'))

                admin_level = admin_check.data.get('admin_level')

              
                if admin_level == "City Admin":
                    return render_template('city_admin_landing.html', level=admin_level)
                elif admin_level == "Barangay Admin" or admin_level == "Barangay Co Admin":
                    if is_need_update:
                        return redirect(url_for('admin_finish_setup'))

                    else:
                        return redirect(url_for('admin_dashboard'))
                else:
                    return render_template('admin/standard_admin.html', level=admin_level)
                
            except Exception as e:
                print(f"Supabase Admin Check Error: {e}")
                return redirect(url_for('login'))
            
    from werkzeug.security import generate_password_hash

    @app.route('/admin/finish_setup', methods=['GET', 'POST'])
    def admin_finish_setup():
        user_id = session.get('user_id')
        if not user_id:
            return redirect(url_for('login'))

        if request.method == 'POST':
            first_name = request.form.get('firstName')
            last_name = request.form.get('lastName')
            middle_name = request.form.get('middleName')
            suffix = request.form.get('suffix')
            new_email = request.form.get('email')
            new_password = request.form.get('password')

            try:
                supabase_connection.table("users_info").update({
                    "first_name": first_name,
                    "last_name": last_name,
                    "middle_name": middle_name,
                    "suffix": suffix,
                    "email": new_email,
                    "is_need_update": False, 
                    "status": "Active"
                }).eq("user_id", user_id).execute()

                # 3. Update login_credentials (Official Login)
                hashed_pw = generate_password_hash(new_password, method="scrypt")
                supabase_connection.table("login_credentials").update({
                    "email": new_email,
                    "password": hashed_pw
                }).eq("user_id", user_id).execute()
                
                supabase_connection.table("validated_email").update({
                    "email": new_email,
                    "valid": "valid"
                }).eq("user_id", user_id).execute()

                # 4. Refresh Session
                session['is_need_update'] = False
                
                flash("Profile setup complete! Welcome to the dashboard.")
                return redirect(url_for('check_admin'))

            except Exception as e:
                print(f"Error finishing setup: {e}")
                flash("An error occurred during setup. Please try again.")
                return redirect(url_for('admin_finish_setup'))

        # If GET, just show the form
        profile = get_or_refresh_profile_info(user_id)
        return render_template('admin_finish_setup.html', profile=profile)
    
    @app.route('/dashboard/admin') # or wherever this template is rendered
    def admin_dashboard():
        user_id = session.get('user_id')  
        profile = get_or_refresh_profile_info(user_id)
        get_brgy()
        if not profile:
            profile = {}
            
        perms = supabase_connection.table("admin_info")\
            .select("*")\
            .eq("user_id", user_id)\
            .maybe_single()\
            .execute()
        
        can_suspend = perms.data.get('can_suspend', False) if perms.data else False
        can_assign_task = perms.data.get('can_assign_task', False)if perms.data else False
        can_manage_report = perms.data.get('can_manage_report', False) if perms.data else False
        can_approve = perms.data.get('can_approve_field_officer', False) if perms.data else False
        can_share_registration_link = perms.data.get('can_share_registration_link', False) if perms.data else False
        can_add_admin = perms.data.get('can_create_co_admin', False) if perms.data else False
        can_manage_admin = perms.data.get('can_manage_admin',False) if perms.data else False


        return render_template('test.html', 
                            profile_info=profile, 
                            is_need_update=profile.get('is_need_update'),
                            can_assign_task = can_assign_task,
                            can_manage_report = can_manage_report
                            )