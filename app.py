from supabase import create_client, Client
from flask import Flask



def create_app():
    app = Flask(__name__)
    app.secret_key = '@r0adWatchSecretk3y'
    

# Make sure these match your actual Supabase credentials
    SUPABASE_URL = "https://qgxsbmxetifpkdhhzbsa.supabase.co"
    SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InFneHNibXhldGlmcGtkaGh6YnNhIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzU0MDQ3MTYsImV4cCI6MjA5MDk4MDcxNn0.oSl0vhawYmYp7VZCIc7I6WfP5GQbu2ehGO97xg-3GpA" 

    supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
    
    from routes import register_routes
    register_routes(supabase, app)

    from login import register_login_routes
    register_login_routes(supabase, app)
    
    from register import register_registration_routes
    register_registration_routes(supabase, app)
    
    from image_analyze import register_image_analyzer
    register_image_analyzer(app)
    
    from city_admin_routes import register_routes as register_city_admin_routes
    register_city_admin_routes(supabase, app)
    
    from brgy_routes import register_routes as register_brgy_routes
    register_brgy_routes(supabase, app)
    
    
    
    
    return app