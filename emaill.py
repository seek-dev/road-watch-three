import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

sender_email = "icea.a12345214@umak.edu.ph"
sender_password = "qkfl upnm rkyk mlbi" # Use the App Password here

def send_confirmation_email(recipient_email, token):
    # CONFIGURATION
  
    
    # Change this to your production URL when you go live
    confirm_url = f"https://leroy-hierocratic-chemosynthetically.ngrok-free.dev/confirm_email/{token}"

    # CREATE EMAIL
    message = MIMEMultipart("alternative")
    message["Subject"] = "Confirm your RoadWatch Signup"
    message["From"] = sender_email
    message["To"] = recipient_email

    html = f"""
    <html>
    <body>
        <h2 style="color: #924293;">Confirm your signup</h2>
        <p>Thank you for joining RoadWatch! Follow the link below to verify your account:</p>
        <p>
            <a href="{confirm_url}" 
               style="background-color: #924293; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px;">
               Confirm your mail
            </a>
        </p>
        <p style="font-size: 0.8rem; color: #777;">If the button doesn't work, copy this link: {confirm_url}</p>
    </body>
    </html>
    """
    
    message.attach(MIMEText(html, "html"))

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(sender_email, sender_password)
            server.sendmail(sender_email, recipient_email, message.as_string())
        print(f"📧 Confirmation email sent to {recipient_email}")
        return True
    except Exception as e:
        print(f"❌ SMTP Error: {e}")
        return False
    
def send_brgy_credentials_email(recipient_email, barangay_name, login_email, password):
    # CREATE EMAIL
    message = MIMEMultipart("alternative")
    message["Subject"] = f"Official Credentials - Barangay {barangay_name}"
    message["From"] = sender_email
    message["To"] = recipient_email

    html = f"""
    <html>
    <body style="font-family: Arial, sans-serif; line-height: 1.6;">
        <h2 style="color: #924293;">RoadWatch Barangay Admin Account</h2>
        <p>Hello,</p>
        <p>An official admin account has been created for <strong>Barangay {barangay_name}</strong>. 
        Please use the following credentials to access the RoadWatch Admin Portal:</p>
        
        <div style="background-color: #f4f4f4; padding: 20px; border-radius: 8px; border: 1px solid #ddd; display: inline-block;">
            <p style="margin: 0;"><strong>Login Email:</strong> {login_email}</p>
            <p style="margin: 5px 0 0 0;"><strong>Temporary Password:</strong> <code style="color: #d63384;">{password}</code></p>
        </div>

        <p>Upon your first login, you will be required to update your profile information.</p>
        <p><strong>Security Note:</strong> Do not share these credentials with unauthorized personnel.</p>
        <br>
        <p style="font-size: 0.8rem; color: #777;">This is an automated message from the RoadWatch City Administration System.</p>
    </body>
    </html>
    """
    
    message.attach(MIMEText(html, "html"))

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(sender_email, sender_password)
            server.sendmail(sender_email, recipient_email, message.as_string())
        print(f"📧 Credentials email sent to {recipient_email}")
        return True
    except Exception as e:
        print(f"❌ SMTP Error: {e}")
        return False