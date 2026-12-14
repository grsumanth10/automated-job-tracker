import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

# --- Configurations ---
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587

SENDER_EMAIL = "anyemail@gmail.com"
SENDER_APP_PASSWORD = "password"  # The 16-letter App Password
RECEIVER_EMAIL = "anyemail@gmail.com"             # Can be the same email address

def send_email_alert(title: str, source: str, link: str, branches: list, roles: list) -> bool:
    """Sends a cleanly formatted HTML email alert for new job matches."""
    try:
        # Create message container
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"🚨 [{source}] New Recruitment Alert: {roles[0] if roles else 'Technical Post'}"
        msg["From"] = SENDER_EMAIL
        msg["To"] = RECEIVER_EMAIL

        # Format branches and roles
        branch_str = ", ".join(branches) if branches else "General / All"
        role_str = ", ".join(roles) if roles else "Technical Officer / Apprentice"

        # Clean title text
        clean_title = title.replace("*", "").strip()
        if clean_title.endswith("Read More"):
            clean_title = clean_title[:-9].strip()

        # HTML body for clean layout in Gmail/Outlook
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; border: 1px solid #e0e0e0; border-radius: 8px; padding: 20px; background-color: #fafafa;">
                <h2 style="color: #0b5ed7; margin-top: 0;">🚨 New Government/PSU Job Alert</h2>
                <hr style="border: none; border-top: 1px solid #eee;">
                
                <p><strong>Organization:</strong> {source}</p>
                <p><strong>Role / Category:</strong> {role_str}</p>
                <p><strong>Eligible Disciplines:</strong> <span style="background-color: #e3f2fd; padding: 3px 6px; border-radius: 4px; color: #0d47a1;">{branch_str}</span></p>
                <p><strong>Notification Summary:</strong><br>{clean_title}</p>
                
                <div style="margin-top: 25px; margin-bottom: 10px;">
                    <a href="{link}" style="background-color: #0b5ed7; color: white; padding: 10px 18px; text-decoration: none; border-radius: 5px; font-weight: bold; display: inline-block;">
                        View Official Notification (PDF)
                    </a>
                </div>
            </div>
            <p style="font-size: 11px; color: #888; margin-top: 15px;">Automated alert from your PSU Job Monitor pipeline.</p>
        </body>
        </html>
        """

        msg.attach(MIMEText(html_content, "html"))

        # Connect to Gmail SMTP server using TLS encryption
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(SENDER_EMAIL, SENDER_APP_PASSWORD)
            server.sendmail(SENDER_EMAIL, RECEIVER_EMAIL, msg.as_string())

        return True
    except Exception as e:
        print(f"Failed to dispatch email: {e}")
        return False

if __name__ == "__main__":
    # Test sending a standalone sample email
    print("Sending test email...")
    success = send_email_alert(
        title="Scientist/Engineer 'SC' Recruitment Notification 2026",
        source="ISRO Test Run",
        link="https://www.isro.gov.in",
        branches=["Electronics", "Mechanical"],
        roles=["Scientist / Engineer 'SC'"]
    )
    if success:
        print("Success! Check your Gmail inbox.")
    else:
        print("Failed to send. Double check your App Password and Email.")