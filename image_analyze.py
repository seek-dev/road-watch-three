import os
import base64
from google import genai
from google.genai import types
from flask import request, jsonify
from flask_cors import CORS

def register_image_analyzer(app):
    CORS(app)

    API_KEY = "AIzaSyBqSmGu6m9F_YNP_SxVB9-k0w5Umo4MNHw"

    client = genai.Client(api_key=API_KEY)

    @app.route('/api/analyze-hazard', methods=['POST'])
    def analyze_hazard():
        try:
            data = request.json
            image_data = data.get('image')

            if not image_data:
                return jsonify({"error": "No image provided"}), 400

            # Remove base64 prefix if present
            if "base64," in image_data:
                image_data = image_data.split("base64,")[1]

            # Convert base64 → bytes
            image_bytes = base64.b64decode(image_data)

            prompt = """
                Act as a Road Safety Expert. Evaluate this hazard.

                If NOT a road hazard (e.g., person, pet, indoor, clear road), return:
                TITLE: INVALID

                Otherwise return EXACTLY:
                TITLE: [Name] | TYPE: [Pavement/Weather/Drainage/Traffic/Obstruction] | SEVERITY: [1-10]

                Rule: If the hazard is a pothole, severity must not exceed 6.
                """

            # Build image part correctly
            image_part = types.Part(
                inline_data=types.Blob(
                    mime_type="image/jpeg",
                    data=image_bytes
                )
            )

            # Call Gemini
            response = client.models.generate_content(
                model="gemini-3-flash-preview",
                contents=[prompt, image_part]
            )

            raw_text = response.text.strip()

            # Safe parsing
            parts = [p.strip() for p in raw_text.split('|')]

            title = parts[0].replace("TITLE:", "").strip() if len(parts) > 0 else "Unknown"
            hazard_type = parts[1].replace("TYPE:", "").strip() if len(parts) > 1 else "Other"
            severity = parts[2].replace("SEVERITY:", "").strip() if len(parts) > 2 else "1"

            result = {
                "title": title,
                "type": hazard_type,
                "severity": severity,
                "isValid": "INVALID" not in title.upper()
            }

            return jsonify(result)

        except Exception as e:
            print(f"Server Error: {e}")
            return jsonify({"error": "AI Analysis failed"}), 500