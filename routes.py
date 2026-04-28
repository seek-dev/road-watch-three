from flask import app, jsonify, render_template, request, redirect, session, url_for, flash
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from requests import get
from supabase_auth import User, datetime
from supabase_auth import User

from supabase_connection import insert_report
from supabase_connection import supabase


import cloudinary
import cloudinary.uploader
import random
import uuid
from datetime import datetime
from flask import request, jsonify, session


cloudinary.config( 
    cloud_name = "dwp8dmkls", 
    api_key = "932864986733633", 
    api_secret = "t1hjPR0CwdigoSLK41GdWLdqUOg", 
    secure = True
)


def register_routes(supabase_connection, app):
    
    @app.route('/')
    def index():
        
        code = request.args.get('code')
        if code:
            return redirect(url_for('auth_callback', code=code))
        return render_template('landing_page.html')
    @app.route('/about')
    def about():
        return render_template('about.html')

    @app.route('/confirm_email/<token>')
    def confirm_email(token):
        try:
            serializer = URLSafeTimedSerializer(app.secret_key)
            payload = serializer.loads(token, salt="email-confirmation", max_age=86400)
            user_id = payload.get("user_id")
            email_ref = payload.get("email")

            if not user_id or not email_ref:
                flash("Invalid or expired confirmation link.")
                return redirect(url_for('login'))

            supabase_connection.table("validated_email") \
                .update({"valid": "valid"}) \
                .eq("email", email_ref) \
                .execute()

            supabase_connection.table("users_info") \
                .update({"status": "Active"}) \
                .eq("user_id", user_id) \
                .execute()

            flash("Account activated! You can now log in.")
            return redirect(url_for('login'))

        except (BadSignature, SignatureExpired):
            flash("Invalid or expired confirmation link.")
            return redirect(url_for('login'))

        except Exception as e:
            print(f"❌ Confirmation Error: {e}")
            flash("An error occurred during confirmation.")
            return redirect(url_for('login'))
    @app.route('/map-view')
    def map_view():
        return render_template('map_view.html')
    
    @app.route('/logout')
    def logout():
        session.clear()
        flash("You have been logged out successfully.", "info")
        return redirect(url_for('index'))
    
    @app.route('/start-capture/report')
    def start_capture_report():
        return render_template('start_capture_report.html')
    
    @app.route('/api/store-audit', methods=['POST'])
    def store_audit():
        data = request.get_json()
        session['pending_audit'] = data
        return {"status": "success"}, 200
    
    @app.route('/api/prepare_report', methods=['POST'])
    def prepare_report():
        data = request.json
        lat = data.get('lat')
        lng = data.get('lng')

        user_id = session.get('user_id')
        user = User.query.get(user_id)

        return jsonify({
            "status": "success",
            "user_context": {
                "user_id": user.id,
                "email": user.email,
                "role": user.role,
                "home_barangay": user.barangay
            },
            "report_context": {
                "latitude": lat,
                "longitude": lng,
                "timestamp": datetime.now().isoformat()
            }
        })
        
    import os
    import base64
    import uuid
    import random
    from datetime import datetime
    from flask import request, jsonify
    

    @app.route('/submit_report', methods=['POST'])
    def submit_report():
        data = request.get_json()
        if not data:
            return jsonify({"status": "error", "message": "No data received"}), 400
            
        report_id = ''.join([str(random.randint(0, 9)) for _ in range(8)])
        unique_set_id = str(uuid.uuid4())
        user_id = session.get('user_id', 'GUEST')

        photos_for_db = []
        angles = ['left', 'center', 'right']
        
        for angle in angles:
            img_base64 = data.get(f'image_{angle}')
            
            if img_base64 and "," in img_base64:
                try:
                    upload_result = cloudinary.uploader.upload(
                        img_base64, 
                        public_id=f"{unique_set_id}_{angle}",
                        folder="reports",
                        overwrite=True,
                        resource_type="image",
                        use_filename=True,
                        unique_filename=False,
                        transformation=[
                            {'quality': "auto", 'fetch_format': "auto"},
                            {'width': 1000, 'crop': "limit"}
                        ]
                    )
                    
                    photos_for_db.append({
                        "report_id": report_id,
                        "user_id": user_id,
                        "path": upload_result.get("secure_url") 
                    })
                except Exception as e:
                    print(f"Cloudinary error ({angle}): {e}")

        report_metadata = {
            "report_id": report_id,
            "user_id": user_id,
            "title": data.get('title'),
            "description": data.get('description'),
            "type": data.get('hazard_type'),
            "street": data.get('address'),
            "barangay": data.get('barangay'),
            "latitude": data.get('latitude'),
            "longitude": data.get('longitude'),
            "status": "Pending",
            "landmark": data.get('land_mark'),
            "created_at": datetime.now().isoformat(),
            "severity": int(data.get('severity', 1)) if str(data.get('severity')).isdigit() else 1
        }

        success = insert_report(report_metadata, photos_for_db)

        if success:
            return jsonify({"status": "success", "report_id": report_id}), 200
        return jsonify({"status": "error", "message": "Database sync failed"}), 500

    @app.route('/get_all_reports', methods=['GET'])
    def get_all_reports():
        try:
            response = supabase.table("reports").select("*").execute()
            
            return jsonify(response.data), 200
        except Exception as e:
            print(f"Error fetching reports: {e}")
            return jsonify([]), 500
        
        
    def get_report_status(report_id):
        try:
            response = supabase.table("reports").select("status").eq("report_id", report_id).single().execute()
            
            if response.data:
                return response.data.get("status")
            return None
            
        except Exception as e:
            print(f"Supabase Error: {e}")
        return None
    
    @app.route('/get_report_photos/<report_id>')
    def get_report_photos(report_id):
        reportStatus = get_report_status(report_id)
        photoTable = ""
        
        if reportStatus == "Pending" or reportStatus == "Assigned":
            photoTable = "photo_path_report"
        
        elif reportStatus == "Ongoing":
            photoTable = "photo_path_repair"
            
        else:
            photoTable = "photo_path_resolved"
            
        try:
      
            response = supabase.table(photoTable).select("path").eq("report_id", report_id).execute()
            
            return jsonify(response.data), 200
        except Exception as e:
            print(f"Error fetching photos: {e}")
            return jsonify([]), 500

    from flask import session

    @app.route('/get_report/<report_id>', methods=['GET'])
    def get_report(report_id):
        try:
            response = supabase.table("reports").select("*").eq("report_id", report_id).single().execute()
            
            if not response.data:
                return jsonify({"error": "Report not found"}), 404

            reporter_id = response.data.get('user_id')
            name_response = supabase.table("users_info").select("*").eq("user_id", reporter_id).single().execute()
            
            if name_response.data:
                first = name_response.data.get('first_name', '')
                last = name_response.data.get('last_name', '')
                middle = name_response.data.get('middle_name', '')
                suffix = name_response.data.get('suffix', '')
                full_name = f"{first} {middle} {last} {suffix}".strip()
            else:
                full_name = "Unknown User"

            report_data = response.data
            report_data['reporter_name'] = full_name
            report_data['viewer_id'] = session.get('user_id') 

            return jsonify(report_data), 200

        except Exception as e:
            print(f"Error fetching report: {e}")
            return jsonify({"error": "Server error"}), 500
            
    @app.route('/vouch_report', methods=['POST'])
    def vouch_report():
        try:
            data = request.get_json()
            report_id = data.get('report_id')
            comment = data.get('comment')

            if not report_id:
                return jsonify({"error": "Missing report_id"}), 400

            report_query = supabase.table("reports") \
                .select("vouch_count","user_id") \
                .eq("report_id", report_id) \
                .single() \
                .execute()

            if not report_query.data:
                return jsonify({"error": "Report not found"}), 404

            reporter_id = report_query.data.get('user_id') or 0
            current_vouch = report_query.data.get('vouch_count') or 0
            new_vouch_total = current_vouch + 1

            update_response = supabase.table("reports") \
                .update({"vouch_count": new_vouch_total}) \
                .eq("report_id", report_id) \
                .execute()
                
            insert_response = supabase.table("report_vouches").insert({
                "report_id": report_id,
                "user_id": session.get('user_id'),
                "comment": comment
            }).execute()
            user_id = session.get('user_id')
            notification(user_id,report_id,comment, reporter_id)
            return jsonify({
                "success": True, 
                "new_count": new_vouch_total
            }), 200

        except Exception as e:
            print(f"Error updating vouch: {e}")
            return jsonify({"error": str(e)}), 500
        
    @app.route('/get-vouches-details/<report_id>')
    def get_vouches_route(report_id):
        try:
            response = supabase.table("report_vouches") \
                .select("comment, users_info(first_name, last_name)") \
                .eq("report_id", report_id) \
                .execute()

            print(f"\n--- Vouches for Report {report_id} ---")
            if not response.data:
                print("No vouches found.")
            else:
                for row in response.data:
                    user = row.get('users_info', {})
                    name = f"{user.get('first_name', '')} {user.get('last_name', '')}"
                    comment = row.get('comment', 'No comment')
                    
                    print(f"User: {name.strip() or 'Anonymous'} | Comment: {comment}")
            print("-----------------------------------\n")

            return jsonify(response.data) 

        except Exception as e:
            print(f"Server Error: {e}")
            return jsonify([]), 500
        
    @app.route('/have-user-vouched/<report_id>')
    def have_user_vouched(report_id):
        user_id = session.get('user_id')
        
        if not user_id:
            return jsonify(False)

        try:
            response = supabase.table("report_vouches") \
                .select("user_id") \
                .eq("report_id", report_id) \
                .eq("user_id", user_id) \
                .execute()

            has_vouched = len(response.data) > 0
            print(has_vouched)
            
            return jsonify(has_vouched)

        except Exception as e:
            print(f"Error checking vouch status: {e}")
            return jsonify(False)
         
    @app.route('/get_all_reports_feed')
    def get_all_reports_feed():
        
        try:
            response = supabase.table("reports").select(
                "*, photo_path_report(path), photo_path_repair(path)"
            ).execute()
            
            reports_from_db = response.data 

            for report in reports_from_db:
                status = report.get("status")
                
                if status == "Ongoing":
                    repair_photos = report.get("photo_path_repair", [])
                    if repair_photos:
                        report["photo_path_report"] = repair_photos


                report.pop("photo_path_repair", None)

            return jsonify(reports_from_db)
            
        except Exception as e:
            print(f"Supabase Error: {e}")
            return jsonify({"error": str(e)}), 500
        
    from datetime import datetime

    def notification(voucher_user_id, report_id, comment, reporter_id):
        
        print(f"Voucher ID: {voucher_user_id} | Target ID: {reporter_id}")
        print(f"Report ID: {report_id} | Comment: {comment}")

        if str(voucher_user_id) == str(reporter_id):
            print("Self-vouch: Skipping notification.")
            return

        clean_comment = comment.strip() if comment and comment.strip() else "No comment left."
        notification_message = f"New Vouch! Your report (ID: {report_id}) has gained community support. Comment: {clean_comment}"

        notification_data = {
            "type": "New Vouch",
            "message": notification_message,
            "target": reporter_id,           
            "related_report_id": report_id,
            "created_at": datetime.now().isoformat()
        }

        try:
            response = supabase.table("notifications").insert(notification_data).execute()
            print("Notification successfully sent to Supabase.")
            return response
        except Exception as e:
            print(f"Error inserting notification: {e}")           
            

    import time

    @app.route('/api/get_latest_notifications')
    def get_latest_notifications():
        user_id = session.get('user_id')
        if not user_id:
            return jsonify([]), 401

        try:
     
            response = supabase.table("notifications") \
                .select("*") \
                .eq("target", user_id) \
                .order("id", desc=True) \
                .limit(5) \
                .execute()
            
            return jsonify(response.data)

        except Exception as e:
        
            if "10035" in str(e):
                print("Socket busy (10035), retrying on next poll...")
                return jsonify([]), 202 
            
            print(f"Polling Error: {e}")
            return jsonify([]), 500

    @app.route('/api/notification/mark_read/<int:notif_id>', methods=['POST'])
    def mark_notification_as_read(notif_id):
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({"error": "Unauthorized"}), 401

        try:
          
            response = supabase.table("notifications") \
                .update({"is_read": True}) \
                .eq("id", notif_id) \
                .eq("target", user_id) \
                .execute()

            if len(response.data) == 0:
                return jsonify({"error": "Notification not found or unauthorized"}), 404

            return jsonify({"status": "success", "data": response.data[0]}), 200

        except Exception as e:
            print(f"Error updating is_read: {e}")
            return jsonify({"error": str(e)}), 500
        

    @app.route('/api/user/update_profile', methods=['POST'])
    def update_profile():
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({"error": "Unauthorized"}), 401

        try:
            
            data = request.get_json()
            

            response = supabase.table("users_info") \
                .update({
                    "first_name": data.get('first_name'),
                    "middle_name": data.get('middle_name'),
                    "last_name": data.get('last_name'),
                    "suffix": data.get('suffix')
                }) \
                .eq("user_id", user_id) \
                .execute()

            return jsonify({"status": "success"})

        except Exception as e:
            print(f"Update Profile Error: {e}")
            return jsonify({"error": str(e)}), 500
            
    @app.route('/api/user/statistics')
    def get_user_statistics():
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({"error": "Unauthorized"}), 401

        try:
          
            
            reports_query = supabase.table("reports") \
                .select("vouch_count, status") \
                .eq("user_id", user_id) \
                .execute()
            
            user_reports = reports_query.data or []
            total_reports = len(user_reports)
            vouches_received = sum(r.get('vouch_count', 0) for r in user_reports)
            total_resolved = sum(1 for r in user_reports if r.get('status') == 'resolved')

     
            vouches_given_query = supabase.table("report_vouches") \
                .select("id", count="exact") \
                .eq("user_id", user_id) \
                .execute()
            
            vouches_given = vouches_given_query.count if vouches_given_query.count else 0

            return jsonify({
                "total_reports": total_reports,
                "vouches_received": vouches_received,
                "vouches_given": vouches_given,
                "total_resolved": total_resolved
            })

        except Exception as e:
            print(f"Stats Error: {e}")
            return jsonify({"error": str(e)}), 500
        

    @app.route('/api/check-duplicates', methods=['GET'])
    def check_duplicates():
        try:
            lat = request.args.get('lat')
            lng = request.args.get('lng')
            
            rpc_res = supabase.rpc('get_nearby_reports', {
                'user_lat': float(lat),
                'user_lng': float(lng),
                'radius_meters': 50.0
            }).execute()

            if not rpc_res.data:
                return jsonify({"exists": False, "reports": []})

            nearby_ids = [r['id'] for r in rpc_res.data]

            db_res = supabase.table("reports") \
                .select("*, photo_path_report(path)") \
                .in_("id", nearby_ids) \
                .execute()

            clean_reports = []

            for r in db_res.data:
                photos = r.get('photo_path_report', [])
           
                center_photo = next((p['path'] for p in photos if '_center' in p['path']), None)
                first_photo = photos[0]['path'] if photos else None
                final_path = center_photo or first_photo
                
                clean_reports.append({
                    **r, 
                    "photo_path_report": photos, 
                    "image_url": f"/{final_path}" if final_path else "/static/assets/warning-icon.png"
                })

            return jsonify({
                "exists": len(clean_reports) > 0,
                "reports": clean_reports
            })

        except Exception as e:
            print(f"Backend Error: {e}")
            return jsonify({"exists": False, "error": str(e)}), 500
        
    @app.route('/get_all_reports/Field-Officer')
    def get_all_reports_feed_Field_Officer():
        fo_id = session.get('user_id')
        try:
        
            response = supabase.table("reports") \
            .select("*, photo_path_report(path)") \
            .eq("assigned_officer_id", fo_id) \
            .ilike("photo_path_report.path", "%_center%") \
            .execute()
            
            reports_from_db = response.data 

            return jsonify(reports_from_db)
            
        except Exception as e:
            print(f"Supabase Error: {e}")
            return jsonify({"error": str(e)}), 500
        
# fo

    def update_report_status_and_add_photos(report_id, stat, photos_for_db):
        print(report_id, stat, photos_for_db)
        fo_id = session.get('user_id')
        photoTable = ""
        if stat == "Ongoing":
            photoTable = "photo_path_repair"
        elif stat == "Resolved":
            photoTable = "photo_path_resolved"
    
        try:
            supabase.table("reports").update({"status": stat}).eq("report_id", report_id).execute()
            
            if photos_for_db:
                formatted_photos = []
                for photo in photos_for_db:
                    formatted_photos.append({
                        "report_id": report_id,
                        "field_officer_id": fo_id, 
                        "path": photo.get("path")
                    })
                
                supabase.table(photoTable).insert(formatted_photos).execute()
            
            return True
        except Exception as e:
            print(f"Supabase Error: {e}")
            return False
            
        

    @app.route('/update_report', methods=['POST'])
    def update_to_ongoing():
        data = request.get_json()
        if not data or 'report_id' not in data:
            return jsonify({"status": "error", "message": "Missing report ID or data"}), 400
        
        report_id = data.get('report_id')
        new_status = data.get('status', 'Ongoing')
        user_id = session.get('user_id', 'GUEST')
        unique_set_id = str(uuid.uuid4())
        
        photos_for_db = []
        labels = ['step1', 'step2', 'step3']
        images = data.get('images', [])

        for i, img_base64 in enumerate(images):
            if img_base64 and "," in img_base64:
                try:
                    folder_path = f"reports/{new_status.lower()}"
                    
                    upload_result = cloudinary.uploader.upload(
                        img_base64, 
                        public_id=f"{report_id}_{unique_set_id}_{labels[i]}",
                        folder=folder_path,
                        overwrite=True,
                        resource_type="image",
                        transformation=[
                            {'quality': "auto", 'fetch_format': "auto"},
                            {'width': 1000, 'crop': "limit"}
                        ]
                    )
                    
                    photos_for_db.append({
                        "report_id": report_id,
                        "field_officer_id": user_id,
                        "path": upload_result.get("secure_url")
                    })
                except Exception as e:
                    print(f"Cloudinary error: {e}")

        success = update_report_status_and_add_photos(report_id, new_status, photos_for_db)

        if success:
            return jsonify({
                "status": "success", 
                "message": f"Report updated to {new_status}",
                "new_status": new_status
            }), 200
            
        return jsonify({"status": "error", "message": "Database update failed"}), 500