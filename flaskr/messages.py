from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
import os
import time
from flaskr import db, csrf
from flaskr.models import Message, User, Post, GroupChat, GroupMessage, group_members
from datetime import datetime
from sqlalchemy import or_, and_

bp = Blueprint('messages', __name__)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@bp.route('/inbox')
@login_required
def inbox():
    """View inbox - all conversations"""
    conversations = db.session.query(User).join(
        Message,
        or_(
            and_(Message.sender_id == User.id, Message.recipient_id == current_user.id),
            and_(Message.recipient_id == User.id, Message.sender_id == current_user.id)
        )
    ).distinct().all()
    
    conv_data = []
    for user in conversations:
        if user.id != current_user.id:
            unread = Message.query.filter_by(
                sender_id=user.id,
                recipient_id=current_user.id,
                is_read=False
            ).count()
            
            last_msg = Message.query.filter(
                or_(
                    and_(Message.sender_id == user.id, Message.recipient_id == current_user.id),
                    and_(Message.sender_id == current_user.id, Message.recipient_id == user.id)
                )
            ).order_by(Message.created_at.desc()).first()
            
            conv_data.append({
                'user': user,
                'unread': unread,
                'last_message': last_msg
            })
    
    conv_data.sort(key=lambda x: x['last_message'].created_at if x['last_message'] else datetime.min, reverse=True)
    
    # Get user's groups
    user_groups = GroupChat.query.filter(
        GroupChat.members.any(User.id == current_user.id)
    ).all()
    
    return render_template('messages/inbox.html', conversations=conv_data, groups=user_groups)

@bp.route('/chat/<int:user_id>')
@login_required
def chat(user_id):
    """Chat with a specific user"""
    other_user = User.query.get_or_404(user_id)
    
    if other_user.id == current_user.id:
        flash('You cannot message yourself!', 'warning')
        return redirect(url_for('messages.inbox'))
    
    messages = Message.query.filter(
        or_(
            and_(Message.sender_id == current_user.id, Message.recipient_id == user_id),
            and_(Message.sender_id == user_id, Message.recipient_id == current_user.id)
        )
    ).order_by(Message.created_at.asc()).all()
    
    Message.query.filter_by(
        sender_id=user_id,
        recipient_id=current_user.id,
        is_read=False
    ).update({'is_read': True})
    db.session.commit()
    
    return render_template('messages/chat.html', other_user=other_user, messages=messages)

@bp.route('/send/<int:user_id>', methods=['POST'])
@login_required
@csrf.exempt
def send_message(user_id):
    """Send a message"""
    try:
        content = request.form.get('content', '').strip()
        image = request.files.get('image')
        
        if not content and not image:
            return jsonify({'success': False, 'error': 'Empty'}), 400
        
        image_path = None
        if image and image.filename:
            if allowed_file(image.filename):
                from flask import current_app
                filename = secure_filename(f"{int(time.time())}_{image.filename}")
                image_path = os.path.join('messages', filename)
                full_path = os.path.join(current_app.root_path, 'static', 'uploads', image_path)
                os.makedirs(os.path.dirname(full_path), exist_ok=True)
                image.save(full_path)
        
        if not content:
            content = ''
        
        message = Message(
            sender_id=current_user.id,
            recipient_id=user_id,
            content=content,
            image_path=image_path
        )
        db.session.add(message)
        db.session.commit()
        
        # Emit real-time notification
        from flaskr.notifications import create_notification
        create_notification(user_id, current_user.id, 'message')
        
        return jsonify({
            'success': True,
            'message': {
                'id': message.id,
                'content': message.content,
                'image_path': message.image_path,
                'sender_id': message.sender_id,
                'created_at': message.created_at.isoformat()
            }
        })
    except Exception as e:
        db.session.rollback()
        print(f"Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500

@bp.route('/new/<int:user_id>')
@login_required
@csrf.exempt
def get_new_messages(user_id):
    """Get new messages"""
    after_id = request.args.get('after', 0, type=int)
    
    messages = Message.query.filter(
        Message.id > after_id,
        or_(
            and_(Message.sender_id == current_user.id, Message.recipient_id == user_id),
            and_(Message.sender_id == user_id, Message.recipient_id == current_user.id)
        )
    ).order_by(Message.created_at.asc()).all()
    
    if messages:
        for msg in messages:
            if msg.sender_id == user_id and msg.recipient_id == current_user.id:
                msg.is_read = True
        db.session.commit()
    
    return jsonify({
        'messages': [{
            'id': msg.id,
            'content': msg.content,
            'image_path': msg.image_path,
            'sender_id': msg.sender_id,
            'created_at': msg.created_at.isoformat()
        } for msg in messages]
    })

@bp.route('/delete/<int:message_id>', methods=['POST'])
@login_required
@csrf.exempt
def delete_message(message_id):
    """Delete a message"""
    message = Message.query.get_or_404(message_id)
    
    if message.sender_id != current_user.id:
        return jsonify({'success': False}), 403
    
    db.session.delete(message)
    db.session.commit()
    
    return jsonify({'success': True})

@bp.route('/unread-count')
@login_required
@csrf.exempt
def unread_count():
    """Get unread count"""
    count = Message.query.filter_by(recipient_id=current_user.id, is_read=False).count()
    return jsonify({'count': count})

@bp.route('/user-status/<int:user_id>')
@login_required
def user_status(user_id):
    """Get user online status"""
    user = User.query.get_or_404(user_id)
    
    is_online = False
    last_seen_text = "Offline"
    
    if user.last_seen and user.is_online:
        time_diff = (datetime.utcnow() - user.last_seen).total_seconds()
        if time_diff < 120:
            is_online = True
            last_seen_text = "Online"
        else:
            user.is_online = False
            db.session.commit()
    
    if not is_online and user.last_seen:
        time_diff = (datetime.utcnow() - user.last_seen).total_seconds()
        minutes = int(time_diff / 60)
        if minutes < 60:
            last_seen_text = f"Last seen {minutes}m ago"
        else:
            hours = int(minutes / 60)
            if hours < 24:
                last_seen_text = f"Last seen {hours}h ago"
            else:
                days = int(hours / 24)
                last_seen_text = f"Last seen {days}d ago"
    
    return jsonify({
        'is_online': is_online,
        'last_seen': last_seen_text
    })


# ============ GROUP CHAT ============

@bp.route('/groups')
@login_required
def groups():
    """List all groups the user belongs to."""
    user_groups = GroupChat.query.filter(
        GroupChat.members.any(User.id == current_user.id)
    ).all()
    return render_template('messages/groups.html', groups=user_groups)


@bp.route('/groups/create', methods=['POST'])
@login_required
@csrf.exempt
def create_group():
    """Create a new group chat."""
    name = request.form.get('name', '').strip()
    member_ids = request.form.getlist('members', type=int)
    
    if not name:
        return jsonify({'success': False, 'error': 'Group name required'}), 400
    
    group = GroupChat(name=name, creator_id=current_user.id)
    group.members.append(current_user)
    
    for mid in member_ids:
        member = User.query.get(mid)
        if member and member.id != current_user.id:
            group.members.append(member)
    
    db.session.add(group)
    db.session.commit()
    
    return jsonify({'success': True, 'group_id': group.id})


@bp.route('/group/<int:group_id>')
@login_required
def group_chat(group_id):
    """View a group chat."""
    group = GroupChat.query.get_or_404(group_id)
    
    if current_user not in group.members:
        flash('You are not a member of this group.', 'danger')
        return redirect(url_for('messages.inbox'))
    
    messages = group.messages.order_by(GroupMessage.created_at.asc()).all()
    
    # Get all users for add member
    all_users = User.query.filter(
        User.id != current_user.id,
        ~User.id.in_([m.id for m in group.members])
    ).all()
    
    return render_template('messages/group_chat.html', group=group, messages=messages, all_users=all_users)


@bp.route('/group/<int:group_id>/send', methods=['POST'])
@login_required
@csrf.exempt
def send_group_message(group_id):
    """Send a message to a group."""
    group = GroupChat.query.get_or_404(group_id)
    
    if current_user not in group.members:
        return jsonify({'success': False, 'error': 'Not a member'}), 403
    
    content = request.form.get('content', '').strip()
    image = request.files.get('image')
    
    if not content and not image:
        return jsonify({'success': False, 'error': 'Empty message'}), 400
    
    image_path = None
    if image and image.filename and allowed_file(image.filename):
        from flask import current_app
        filename = secure_filename(f"grp_{int(time.time())}_{image.filename}")
        image_path = os.path.join('groups', filename)
        full_path = os.path.join(current_app.root_path, 'static', 'uploads', image_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        image.save(full_path)
    
    msg = GroupMessage(
        group_id=group_id,
        sender_id=current_user.id,
        content=content or '',
        image_path=image_path
    )
    db.session.add(msg)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': {
            'id': msg.id,
            'content': msg.content,
            'image_path': msg.image_path,
            'sender_id': msg.sender_id,
            'sender_name': current_user.full_name,
            'sender_avatar': current_user.avatar,
            'created_at': msg.created_at.isoformat()
        }
    })


@bp.route('/group/<int:group_id>/add-member', methods=['POST'])
@login_required
@csrf.exempt
def add_group_member(group_id):
    """Add a member to a group."""
    group = GroupChat.query.get_or_404(group_id)
    
    if current_user not in group.members:
        return jsonify({'success': False, 'error': 'Not a member'}), 403
    
    user_id = request.form.get('user_id', type=int)
    user = User.query.get_or_404(user_id)
    
    if user in group.members:
        return jsonify({'success': False, 'error': 'Already a member'}), 400
    
    group.members.append(user)
    db.session.commit()
    
    return jsonify({'success': True, 'username': user.username, 'name': user.full_name})


@bp.route('/group/<int:group_id>/leave', methods=['POST'])
@login_required
@csrf.exempt
def leave_group(group_id):
    """Leave a group."""
    group = GroupChat.query.get_or_404(group_id)
    
    if current_user not in group.members:
        return jsonify({'success': False, 'error': 'Not a member'}), 403
    
    group.members.remove(current_user)
    db.session.commit()
    
    flash(f'You left the group "{group.name}".', 'info')
    return redirect(url_for('messages.inbox'))


@bp.route('/group/<int:group_id>/messages')
@login_required
@csrf.exempt
def get_group_messages(group_id):
    """Get new group messages for polling."""
    group = GroupChat.query.get_or_404(group_id)
    after_id = request.args.get('after', 0, type=int)
    
    messages = GroupMessage.query.filter(
        GroupMessage.group_id == group_id,
        GroupMessage.id > after_id
    ).order_by(GroupMessage.created_at.asc()).all()
    
    return jsonify({
        'messages': [{
            'id': msg.id,
            'content': msg.content,
            'image_path': msg.image_path,
            'sender_id': msg.sender_id,
            'sender_name': msg.sender.full_name,
            'sender_avatar': msg.sender.avatar,
            'created_at': msg.created_at.isoformat()
        } for msg in messages]
    })
