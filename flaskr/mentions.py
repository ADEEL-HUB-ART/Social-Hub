import re
from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from flaskr.models import User
from markupsafe import Markup, escape

bp = Blueprint('mentions', __name__)

MENTION_REGEX = re.compile(r'@(\w{3,80})')


def parse_mentions(text):
    """Extract list of mentioned usernames from text."""
    if not text:
        return []
    return list(set(MENTION_REGEX.findall(text)))


def render_mentions(text):
    """Replace @username with clickable profile links."""
    if not text:
        return ''
    
    def replace_mention(match):
        username = match.group(1)
        user = User.query.filter_by(username=username).first()
        if user:
            return f'<a href="/auth/profile/{username}" class="mention-link text-primary fw-bold text-decoration-none">@{username}</a>'
        return match.group(0)
    
    escaped_text = str(escape(text))
    result = MENTION_REGEX.sub(replace_mention, escaped_text)
    return Markup(result)


def notify_mentioned_users(text, actor, post_id=None, comment_id=None):
    """Create notifications for all mentioned users in text."""
    if not text:
        return
    
    from flaskr.notifications import create_notification
    usernames = parse_mentions(text)
    
    for username in usernames:
        user = User.query.filter_by(username=username).first()
        if user and user.id != actor.id:
            create_notification(
                user.id, actor.id, 'mention',
                post_id=post_id, comment_id=comment_id
            )


@bp.route('/api/users/suggest')
@login_required
def user_suggest():
    """Return matching usernames for @mention autocomplete."""
    q = request.args.get('q', '').strip()
    if len(q) < 1:
        return jsonify([])
    
    users = User.query.filter(
        User.username.ilike(f'{q}%'),
        User.id != current_user.id,
        User.is_active == True
    ).limit(10).all()
    
    return jsonify([{
        'username': u.username,
        'name': u.full_name,
        'avatar': u.avatar
    } for u in users])
