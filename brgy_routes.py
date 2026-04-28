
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
    
    @app.route('/api/get-brgy-logo')
    def get_brgy_logo():
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({"logo_url": url_for('static', filename='assets/cctv.png')})

        try:
            # 1. Get user's barangay
            admin_info = supabase_connection.table("admin_address") \
                .select("barangay") \
                .eq("admin_id", user_id) \
                .single().execute()
                

            if admin_info.data:
                brgy_name = admin_info.data.get('barangay')

                # 2. Get photo_path from barangay_list
                brgy_data = supabase_connection.table("barangay_list") \
                    .select("photo_path") \
                    .eq("barangay", brgy_name) \
                    .single().execute()

                if brgy_data.data and brgy_data.data.get('photo_path'):
                    raw_path = brgy_data.data.get('photo_path')
                    
                    # 3. Format using your existing proxy-image route
                    # This matches your renderCards logic: /proxy-image?url=...
                    logo_url = f"/proxy-image?url={raw_path}"
                    return jsonify({"logo_url": logo_url})

        except Exception as e:
            print(f"Logo Fetch Error: {str(e)}")
        
        return jsonify({"logo_url": url_for('static', filename='assets/cctv.png')})
    
    @app.route('/api/get-brgy-name')
    def get_brgy_name():
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({"brgy_name": "Unknown"})

        try:
            admin_info = supabase_connection.table("admin_address") \
                .select("barangay") \
                .eq("admin_id", user_id) \
                .single().execute()

            if admin_info.data:
                brgy_name = admin_info.data.get('barangay')
                return jsonify({"brgy_name": brgy_name})

        except Exception as e:
            print(f"Error fetching barangay name: {e}")

        return jsonify({"brgy_name": "Unknown"})

    @app.route('/api/get-hazard-status')
    def get_hazard_status():
        user_id = session.get('user_id')
        if not user_id: return jsonify([])

        try:
            # Get Admin Barangay
            admin = supabase_connection.table("admin_address").select("barangay").eq("admin_id", user_id).single().execute()
            brgy_name = admin.data.get('barangay')

            response = supabase_connection.table("reports").select("""
                *""").eq("barangay", brgy_name).order("id", desc=True).execute()
            return jsonify(response.data)

        except Exception as e:
            print(f"Fetch Error: {e}")
            return jsonify([])
        
    @app.route('/api/get-report-details/<int:report_id>')
    def get_report_details(report_id):
        user_id = session.get('user_id')
        if not user_id: 
            return jsonify({"error": "Unauthorized"}), 401

        try:
            # Fetch the specific report and JOIN the photo table here
            response = supabase_connection.table("reports").select("""
                *,
                photo_path_report(path),
                report_vouches(user_id, comment)
            """).eq("id", report_id).single().execute()

            return jsonify(response.data)

        except Exception as e:
            print(f"Detail Fetch Error: {e}")
            return jsonify({"error": str(e)}), 500
        
   
    
        
        
    @app.route('/get_all_reports_feed/brgy')
    def get_all_reports_feed_brgy():
        brgy = session.get('brgy')
        try:
            # We join photos, the reporter's info, AND the vouches (with the voucher's name)
            response = supabase_connection.table("reports").select(
                """
                *,
                photo_path_report(path),
                users_info!reports_user_id_fkey(first_name, last_name),
                report_vouches(
                    comment, date_vouched,
                    users_info(first_name, last_name)
                )
                """
            ).eq("barangay", brgy).neq("status", "Rejected").execute()

            return jsonify(response.data)
        except Exception as e:
            print(f"Error: {e}")
            return jsonify([]), 500
        
    @app.route('/brgy_admin/team_management')
    def brgy_team_management():
        user_id = session.get('user_id')
        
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

        return render_template('brgy_team_management.html', 
                               can_suspend = can_suspend,
                               can_assign_task = can_assign_task,
                               can_manage_report = can_manage_report,
                               can_approve = can_approve,
                               can_share_registration_link = can_share_registration_link,
                               can_add_admin = can_add_admin,
                               can_manage_admin = can_manage_admin)

    @app.route('/analytics')
    def analytics():
        # Check if user is logged in
        if 'user_id' not in session:
            return redirect(url_for('login'))
            
        return render_template('with_base.html')
        

    @app.route('/get_brgy_admins')
    def get_brgy_admins():
        brgy = session.get('brgy')
        if not brgy:
            return jsonify([]), 400

        try:
            response = supabase_connection.table("admin_address") \
                .select("""
                    admin_id,
                    barangay,
                    users_info!admin_address_admin_id_fkey (
                        user_id,
                        first_name,
                        last_name,
                        admin_info!admin_info_user_id_fkey (
                            admin_level
                        )
                    )
                """) \
                .eq("barangay", brgy).neq("admin_id", session.get('user_id')) \
                .execute()

            team_members = []
            
            for row in response.data:
                user = row.get('users_info')
                if user:
                    admin_data = user.get('admin_info', [])
                    level = "Staff" 
                    
                    if isinstance(admin_data, list) and len(admin_data) > 0:
                        level = admin_data[0].get('admin_level', 'Staff')
                    elif isinstance(admin_data, dict):
                        level = admin_data.get('admin_level', 'Staff')

                    team_members.append({
                        'user_id': user.get('user_id'),
                        'first_name': user.get('first_name'),
                        'last_name': user.get('last_name'),
                        'admin_level': level
                    })
            return jsonify(team_members)

        except Exception as e:
            print(f"Error fetching team: {e}")
            return jsonify([]), 500
    
            
    @app.route('/create/co_barangay_account', methods=['POST'])
    def create_co_barangay_account():
        creator_id = session.get('user_id')
        brgy = session.get('brgy')
        
        if not creator_id or not brgy:
            return jsonify({"success": False, "message": "Unauthorized session."}), 401

        try:
            data = request.json
            
            first_name = data.get('first_name', '').strip()
            last_name = data.get('last_name', '').strip()
            target_notification_email = data.get('email')
            admin_level = data.get('admin_level', 'Barangay Co Admin')
            
            can_suspend = data.get('perm_suspend_officer', False)
            can_assign = data.get('perm_assign_task', False)
            can_manage_report = data.get('perm_manage_report', False)
            can_share = data.get('perm_share_link', False)
            can_create = data.get('perm_create_admin', False)
            can_manage_admin = data.get('perm_can_manage_admin', False)
            can_approve = data.get('perm_approve_officer', False)

        
            clean_brgy = brgy.lower().replace(" ", "-")
            clean_name = f"{first_name.lower()}-{last_name.lower()}".replace(" ", "")
            login_email = f"brgy-{clean_brgy}-{clean_name}@roadwatch.ph"

            # 3. Generate Unique 8-character User ID
            new_uid = ""
            while True:
                prepare_uid = str(uuid.uuid4())[:8]
                check_id = supabase_connection.table("users_info").select("user_id").eq("user_id", prepare_uid).execute()
                if not check_id.data:
                    new_uid = prepare_uid
                    break

            # 4. Generate & Hash Temporary Password
            # Format: Brgy-XXXX (e.g., Brgy-A4B9)
            random_suffix = ''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(4))
            raw_password = f"Brgy-{random_suffix}"
            
            hashed_password = generate_password_hash(
                raw_password,
                method="scrypt",
                salt_length=16,
            )

            # --- DATABASE TRANSACTIONS ---

            # 5. Insert Account Credentials
            supabase_connection.table("login_credentials").insert({
                "user_id": new_uid,
                "email": login_email,
                "password": hashed_password,
            }).execute()

            # 6. Auto-Validate Email entry
            supabase_connection.table("validated_email").insert({
                "user_id": new_uid,
                "email": login_email,
                "valid": "valid", 
            }).execute()

            # 7. Core User Profile
            supabase_connection.table("users_info").insert({
                "user_id": new_uid,
                "first_name": first_name, 
                "last_name": last_name,
                "role": "Admin",               
                "status": "Active",
                "email": login_email,
                "is_need_update": True       
            }).execute()

            # 8. Geographic Assignment
            supabase_connection.table("admin_address").insert({
                "admin_id": new_uid,
                "barangay": brgy,
                "city": "Taguig",
            }).execute()
            
            supabase_connection.table("admin_info").insert({
                "user_id": new_uid,
                "created_by_user_id" : creator_id,
                "admin_level": admin_level,
                "can_suspend": can_suspend,
                "can_assign_task": can_assign,
                "can_manage_report": can_manage_report,
                "can_approve_field_officer": can_approve, 
                "can_share_registration_link": can_share,
                "can_create_co_admin": can_create,
                "can_manage_admin": can_manage_admin,
            }).execute()
            
            email_sent = send_brgy_credentials_email(
                target_notification_email, 
                f"{first_name} {last_name}", 
                login_email, 
                raw_password
            )

            if not email_sent:
                print(f"⚠️ Email notification failed for {target_notification_email}")

            return jsonify({
                "success": True,
                "message": f"Administrative account generated for {first_name} {last_name}.",
                "data": {
                    "login_email": login_email,
                    "temp_pass": raw_password,
                    "uid": new_uid
                }
            })

        except Exception as e:
            print(f"❌ Critical Error in Co-Admin creation: {e}")
            return jsonify({"success": False, "message": "An error occurred while creating the account."}), 500     
        
    @app.route('/get_admin_details/<user_id>')
    def get_admin_details(user_id):
        try:
            query = supabase_connection.table("admin_info") \
                        .select("*, users_info(first_name, last_name, email)") \
                        .eq("user_id", user_id) \
                        .maybe_single() \
                        .execute()            
            if not query.data:
                return {"error": True, "message": "Admin record not found"}, 404
                
            return {"data": query.data}, 200
        except Exception as e:
            return {"error": True, "message": str(e)}, 500
        
    @app.route('/update_admin_privileges', methods=['POST'])
    def update_admin_privileges():
        try:
            data = request.json
            user_id = data.get('user_id')

            if not user_id:
                return jsonify({"message": "User ID is missing"}), 400

            # Remove user_id from data so we don't try to update the ID column itself
            update_data = {k: v for k, v in data.items() if k != 'user_id'}

            # Perform the update in Supabase
            result = supabase_connection.table("admin_info") \
                .update(update_data) \
                .eq("user_id", user_id) \
                .execute()

            return jsonify({"status": "success", "data": result.data}), 200

        except Exception as e:
            print(f"Update Error: {e}")
            return jsonify({"status": "error", "message": str(e)}), 500
        
    def get_pending_field_officers(supabase, barangay_name):
        try:
   
            response = supabase.table("field_officer_info") \
                .select("""
                    user_id,
                    invited_by_user_id,
                    barangay,
                    is_approved,
                    officer:users_info!field_officer_info_user_id_fkey(first_name, last_name),
                    inviter:users_info!field_officer_info_invited_by_user_id_fkey(first_name, last_name)
                """) \
                .eq("barangay", barangay_name) \
                .eq("is_approved", "false") \
                .execute()

            formatted_data = []
            for row in response.data:
                # Extract Officer Name
                off = row.get('officer', {})
                off_name = f"{off.get('first_name', '')} {off.get('last_name', '')}".strip()
                
                # Extract Inviter Name
                inv = row.get('inviter', {})
                inv_name = f"{inv.get('first_name', 'System')} {inv.get('last_name', '')}".strip()

                formatted_data.append({
                    "user_id": row['user_id'],
                    "name": off_name or "Unknown Officer",
                    "invited_by_id": row['invited_by_user_id'],
                    "invited_by_name": inv_name or "Unknown Admin",
                    "barangay": row['barangay']
                })
            
            return formatted_data
        except Exception as e:
            print(f"Error: {e}")
            return [] 
        
    @app.route('/api/pending-officers')
    def pending_officers_api():
        admin_barangay = session.get('brgy')
        
        if not admin_barangay:
            return jsonify({"error": "No barangay context found"}), 400
            
        officers = get_pending_field_officers(supabase_connection, admin_barangay)
        print(officers)
        return jsonify(officers)
    
    
    @app.route('/api/approve-officer/<user_id>', methods=['POST'])
    def approve_officer(user_id):
        print(user_id)
        
        try:
            supabase_connection.table("field_officer_info").update({"is_approved": "True"}).eq("user_id", user_id).execute()
            return jsonify({"success": True}), 200
        except:
            return jsonify({"success": False}), 500

    @app.route('/api/reject-officer/<user_id>', methods=['POST'])
    def reject_officer(user_id):
    
        try:
            supabase_connection.table("users_info").update({"status": "Rejected"}).eq("user_id", user_id).execute()
            supabase_connection.table("field_officer_info").update({"is_approved": "Rejected"}).eq("user_id", user_id).execute()

            return jsonify({"success": True}), 200
        except:
            return jsonify({"success": False}), 500
        
    @app.route('/api/approved-officers')
    def get_approved_officers_api():
        admin_barangay = session.get('brgy', '').strip()
        if not admin_barangay:
            return jsonify([])

        try:
            # We specify the specific foreign key for the officer's info
            response = supabase_connection.table("field_officer_info") \
                .select("""
                    user_id,
                    barangay,
                    users_info!field_officer_info_user_id_fkey(first_name, last_name, status)
                """) \
                .eq("barangay", admin_barangay) \
                .eq("is_approved", "True") \
                .neq("users_info.status", "Rejected") \
                .execute()
            
            formatted = []
            for row in response.data:
                u = row.get('users_info', {})
                formatted.append({
                    "user_id": row['user_id'],
                    "name": f"{u.get('first_name', '')} {u.get('last_name', '')}",
                    "status": u.get('status', 'Active')
                })
            
            return jsonify(formatted)
        except Exception as e:
            print(f"Error: {e}")
            return jsonify([])
            
    from urllib.parse import unquote

    @app.route('/api/suspend-officer/<user_id>', methods=['POST'])
    def suspend_officer(user_id):
        try:
            clean_user_id = unquote(user_id).strip()
            print(f"Attempting to suspend: {clean_user_id}") 

            # 2. Update Supabase using the cleaned ID
            result = supabase_connection.table("users_info") \
                .update({"status": "Suspended"}) \
                .eq("user_id", clean_user_id) \
                .execute()

            print(f"Supabase Rows Affected: {len(result.data)}")
            
            if len(result.data) == 0:
                print(f"No match found for: {clean_user_id}")
                return jsonify({"success": False, "error": "No record updated"}), 404

            return jsonify({"success": True}), 200
        except Exception as e:
            print(f"Error: {e}")
            return jsonify({"success": False, "error": str(e)}), 500
        
    @app.route('/api/activate-officer/<user_id>', methods=['POST'])
    def activate_officer(user_id):
        try:
            clean_user_id = unquote(user_id).strip()
            print(f"Attempting to suspend: {clean_user_id}") 

            result = supabase_connection.table("users_info") \
                .update({"status": "Active"}) \
                .eq("user_id", clean_user_id) \
                .execute()

            print(f"Supabase Rows Affected: {len(result.data)}")
            
            if len(result.data) == 0:
                print(f"No match found for: {clean_user_id}")
                return jsonify({"success": False, "error": "No record updated"}), 404

            return jsonify({"success": True}), 200
        except Exception as e:
            print(f"Error: {e}")
            return jsonify({"success": False, "error": str(e)}), 500
        
    @app.route('/brgy_admin/analytics')
    def brgy_admin_analytics():
        user_id = session.get('user_id')
        if session.get('role') != "Admin":
            return redirect(url_for('login'))
        else:
            return render_template('brgy_analytics.html')

    def clean_street_name(full_street):
        if not full_street:
            return "Unknown"
        # Splits by comma and takes the first part (e.g., "Consular Road")
        return full_street.split(',')[0].strip()

    import datetime

    @app.route('/api/analytics-data')
    def get_analytics_data():
        brgy = session.get('brgy')
        view_type = request.args.get('type', 'daily')
        target_date = request.args.get('date')
        target_month = request.args.get('month')
        target_year = request.args.get('year')

        query = supabase_connection.table("reports")\
        .select("*")\
        .eq("barangay", brgy) \

        if view_type == 'daily' and target_date:
            query = query.gte("submitted_at", f"{target_date} 00:00:00") \
                        .lte("submitted_at", f"{target_date} 23:59:59")
        
        elif view_type == 'monthly' and target_month:
            year, month = map(int, target_month.split('-'))
            start_date = f"{target_month}-01 00:00:00"
            if month == 12:
                end_date = f"{year + 1}-01-01 00:00:00"
            else:
                end_date = f"{year}-{month + 1:02d}-01 00:00:00"
            query = query.gte("submitted_at", start_date).lt("submitted_at", end_date)

        elif view_type == 'yearly' and target_year:
            query = query.gte("submitted_at", f"{target_year}-01-01 00:00:00") \
                        .lte("submitted_at", f"{target_year}-12-31 23:59:59")

        response = query.execute()
        data = response.data

        total = len(data)
        stats = {
            "Pending": 0,
            "Assigned": 0,
            "Ongoing": 0,
            "Resolved": 0,
            "Rejected": 0
        }
        
        categories = {
            "Pavement": 0, 
            "Weather": 0, 
            "Drainage": 0, 
            "Traffic": 0, 
            "Obstruction": 0
        }
        
        streets_count = {}

        for report in data:
            status = report.get('status')
            if status in stats:
                stats[status] += 1
            
            rtype = report.get('type')
            if rtype in categories:
                categories[rtype] += 1
            
            street_raw = report.get('street')
            cleaned_s = clean_street_name(street_raw)
            streets_count[cleaned_s] = streets_count.get(cleaned_s, 0) + 1

        sorted_rankings = sorted(categories.items(), key=lambda x: x[1], reverse=True)
        
        if streets_count:
            top_location = max(streets_count, key=streets_count.get)
        else:
            top_location = "No reports"

        res_rate = "0%"
        if total > 0:
            res_rate = f"{(stats['Resolved'] / total * 100):.1f}%"

        return jsonify({
            "total": total,
            "resolved": stats["Resolved"],
            "pending": stats["Pending"],
            "assigned": stats["Assigned"],
            "wip": stats["Ongoing"],
            "rejected": stats["Rejected"],
            "top_location": top_location,
            "resolution_rate": res_rate,
            "categories": categories,
            "rankings": [item[0] for item in sorted_rankings],
            "chart_data": [
                categories["Pavement"], 
                categories["Weather"], 
                categories["Drainage"], 
                categories["Traffic"], 
                categories["Obstruction"]
            ]
        })
            
    @app.route('/api/get-active-officers')
    def get_active_officers():
        admin_barangay = session.get('brgy', '').strip()
        if not admin_barangay:
            return jsonify([])

        try:
            officers_res = supabase_connection.table("field_officer_info") \
                .select("""
                    user_id,
                    users_info!field_officer_info_user_id_fkey(first_name, last_name, status)
                """) \
                .eq("barangay", admin_barangay) \
                .eq("is_approved", "True") \
                .execute()
            
            active_officers = [
                row for row in officers_res.data 
                if row.get('users_info', {}).get('status') == 'Active'
            ]

            active_tasks_res = supabase_connection.table("reports") \
                .select("assigned_officer_id") \
                .in_("status", ["Assigned", "Working in Progress"]) \
                .execute()
            
            task_counts = {}
            for r in active_tasks_res.data:
                oid = r.get('assigned_officer_id')
                if oid:
                    task_counts[oid] = task_counts.get(oid, 0) + 1

            formatted = []
            for row in active_officers:
                u = row.get('users_info', {})
                user_id = row['user_id']
                formatted.append({
                    "user_id": user_id,
                    "name": f"{u.get('first_name', '')} {u.get('last_name', '')}",
                    "current_tasks": task_counts.get(user_id, 0)
                })
            
            return jsonify(formatted)
        except Exception as e:
            print(f"Error fetching officers: {e}")
            return jsonify([])
   
    from datetime import datetime, timezone
    @app.route('/api/set-officer-task/<report_id>/<officer_id>', methods=['POST'])
    def set_officer_task(report_id, officer_id):
        admin_barangay = session.get('brgy', '').strip()
        force_reassign = request.args.get('force', 'false').lower() == 'true'

        if not admin_barangay:
            return jsonify({"success": False, "message": "Unauthorized"}), 401

        try:
            check_res = supabase_connection.table("reports") \
                .select("assigned_officer_id, status") \
                .eq("report_id", report_id) \
                .single() \
                .execute()

            if check_res.data and check_res.data.get('assigned_officer_id') and not force_reassign:
                return jsonify({
                    "success": False, 
                    "already_assigned": True,
                    "message": f"Already assigned to {check_res.data['assigned_officer_id']}"
                }), 200 

            now_iso = datetime.now(timezone.utc).isoformat()
            update_res = supabase_connection.table("reports") \
                .update({
                    "assigned_officer_id": officer_id,
                    "assigned_at": now_iso,
                    "status": "Assigned"
                }) \
                .eq("report_id", report_id) \
                .eq("barangay", admin_barangay) \
                .execute()

            return jsonify({"success": True, "message": "Assignment updated successfully"})

        except Exception as e:
            return jsonify({"success": False, "message": str(e)}), 500
        
    @app.route('/api/reject-report/<report_id>', methods=['POST'])
    def reject_report(report_id):
        admin_barangay = session.get('brgy', '').strip()
        if not admin_barangay:
            return jsonify({"success": False, "message": "Unauthorized"}), 401

        data = request.get_json()
        reason = data.get('reason', 'Rejected by Administrator')

        try:
            update_res = supabase_connection.table("reports") \
                .update({
                    "status": "Rejected",
                    "reason_for_rejection": reason,
                }) \
                .eq("report_id", report_id) \
                .eq("barangay", admin_barangay) \
                .execute()

            if not update_res.data:
                return jsonify({"success": False, "message": "Report not found"}), 404

            return jsonify({"success": True, "message": "Report rejected"})

        except Exception as e:
            return jsonify({"success": False, "message": str(e)}), 500
            
    @app.route('/api/officer-stats/<officer_id>')
    def get_officer_stats(officer_id):
        try:
            response = supabase_connection.table("reports").select("status").eq("assigned_officer_id", officer_id).execute()
            
            reports = response.data
            stats = {
                "pending": 0,
                "ongoing": 0,
                "resolved": 0
            }
            
            for report in reports:
                status = str(report.get("status", "")).lower()
                if status == "pending" or status == "assigned":
                    stats["pending"] += 1
                elif status == "ongoing":
                    stats["ongoing"] += 1
                elif status == "resolved":
                    stats["resolved"] += 1
                    
            return jsonify(stats), 200

        except Exception as e:
            print(f"Error: {e}")
            return jsonify({"pending": 0, "ongoing": 0, "resolved": 0}), 500
        
    @app.route('/update_profile_names', methods=['POST'])
    def update_profile_names():
        try:
            data = request.get_json()
            user_id = session.get('user_id')
            
            if not user_id:
                return jsonify({"status": "error", "message": "Unauthorized"}), 401

            update_data = {
                "first_name": data.get('first_name'),
                "middle_name": data.get('middle_name'),
                "last_name": data.get('last_name'),
                "suffix": data.get('suffix')
            }

            response = supabase_connection.table("profiles").update(update_data).eq("id", user_id).execute()
            
            return jsonify({"status": "success", "data": response.data}), 200

        except Exception as e:
            return jsonify({"status": "error", "message": str(e)}), 500

    @app.route('/get_user_profile')
    def get_user_profile():
        try:
            user_id = session.get('user_id')
            email = session.get('email')
            
            if not user_id:
                return jsonify({"error": "Unauthorized"}), 401

            response = supabase_connection.table("profiles").select("*").eq("id", user_id).single().execute()
            
            profile_data = response.data
            profile_data['email'] = email
            
            return jsonify(profile_data), 200

        except Exception as e:
            return jsonify({"error": str(e)}), 500