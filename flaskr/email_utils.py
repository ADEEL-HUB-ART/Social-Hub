import random
import string
from datetime import datetime, timedelta
from flask_mail import Message
from flaskr import mail, db
from flaskr.models import OTP

def generate_otp():
    """Generate 6-digit OTP"""
    return ''.join(random.choices(string.digits, k=6))

def send_otp_email(email, purpose='registration'):
    """Send OTP to email"""
    from flask import current_app
    
    # Delete old unused OTPs for this email
    OTP.query.filter_by(email=email, purpose=purpose, is_used=False).delete()
    
    # Generate new OTP
    otp_code = generate_otp()
    expires_at = datetime.utcnow() + timedelta(minutes=10)
    
    # Save to database
    otp = OTP(email=email, otp_code=otp_code, purpose=purpose, expires_at=expires_at)
    db.session.add(otp)
    db.session.commit()
    
    # Send email
    subject = 'Your OTP Code' if purpose == 'registration' else 'Password Reset OTP'
    body = f'''
    Your OTP code is: {otp_code}
    
    This code will expire in 10 minutes.
    
    If you didn't request this, please ignore this email.
    '''
    
    msg = Message(
        subject, 
        sender=current_app.config['MAIL_USERNAME'],
        recipients=[email], 
        body=body
    )
    mail.send(msg)
    
    return True

def verify_otp(email, otp_code, purpose='registration'):
    """Verify OTP code"""
    otp = OTP.query.filter_by(
        email=email,
        otp_code=otp_code,
        purpose=purpose,
        is_used=False
    ).first()
    
    if not otp:
        return False
    
    if datetime.utcnow() > otp.expires_at:
        return False
    
    # Mark as used
    otp.is_used = True
    db.session.commit()
    
    return True
