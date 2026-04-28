

def register_routes_functions(supabase_connection, app):
    
    @app.route('/filter/my-reports')
    def filter_my_reports():
        print("Filtering My Reports...")