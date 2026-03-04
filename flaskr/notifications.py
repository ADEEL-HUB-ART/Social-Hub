from flaskr import db
from flaskr.models import Notification


def create_notification(user_id, actor_id, type, post_id=None, comment_id=None):
    """Create a notification and emit it via SocketIO if available."""
    # Don't notify yourself
    if user_id == actor_id:
        return None

    notification = Notification(
        user_id=user_id,
        actor_id=actor_id,
        type=type,
        post_id=post_id,
        comment_id=comment_id
    )
    db.session.add(notification)
    db.session.commit()

    # Emit real-time notification via SocketIO
    try:
        from flaskr import socketio
        from flaskr.models import User
        actor = User.query.get(actor_id)
        
        type_messages = {
            'like': 'liked your post',
            'comment': 'commented on your post',
            'follow': 'started following you',
            'friend_request': 'sent you a friend request',
            'friend_accept': 'accepted your friend request',
            'mention': 'mentioned you',
            'share': 'shared your post',
            'message': 'sent you a message',
        }
        
        message = type_messages.get(type, 'interacted with your content')
        
        socketio.emit('new_notification', {
            'id': notification.id,
            'type': type,
            'message': f'{actor.full_name} {message}',
            'actor_name': actor.full_name,
            'actor_avatar': actor.avatar,
            'post_id': post_id,
            'created_at': notification.created_at.isoformat()
        }, room=f'user_{user_id}')
    except Exception as e:
        print(f"SocketIO emit error: {e}")

    return notification
