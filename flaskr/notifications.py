from flaskr import db
from flaskr.models import Notification

def create_notification(user_id, actor_id, notification_type, post_id=None, comment_id=None):
    """Create a notification"""
    # Don't notify yourself
    if user_id == actor_id:
        return
    
    # Check if similar notification already exists (avoid duplicates)
    existing = Notification.query.filter_by(
        user_id=user_id,
        actor_id=actor_id,
        type=notification_type,
        post_id=post_id,
        is_read=False
    ).first()
    
    if existing:
        return  # Don't create duplicate
    
    notification = Notification(
        user_id=user_id,
        actor_id=actor_id,
        type=notification_type,
        post_id=post_id,
        comment_id=comment_id
    )
    db.session.add(notification)
    db.session.commit()

def get_unread_count(user_id):
    """Get count of unread notifications"""
    return Notification.query.filter_by(user_id=user_id, is_read=False).count()
