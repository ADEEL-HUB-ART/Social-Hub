import os
import logging
from datetime import datetime
from flask import Flask, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_mail import Mail
from flask_migrate import Migrate
from flask_caching import Cache
from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_socketio import SocketIO
from config import Config

from sqlalchemy import MetaData

naming_convention = {
    "ix": 'ix_%(column_0_label)s',
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s"
}

db = SQLAlchemy(metadata=MetaData(naming_convention=naming_convention))
login_manager = LoginManager()
mail = Mail()
migrate = Migrate()
cache = Cache(config={'CACHE_TYPE': 'simple'})
csrf = CSRFProtect()
limiter = Limiter(key_func=get_remote_address, default_limits=["200 per minute"])
socketio = SocketIO()


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Configure logging
    if not app.debug:
        handler = logging.StreamHandler()
        handler.setLevel(logging.INFO)
        formatter = logging.Formatter(
            '[%(asctime)s] %(levelname)s in %(module)s: %(message)s'
        )
        handler.setFormatter(formatter)
        app.logger.addHandler(handler)
        app.logger.setLevel(logging.INFO)
        app.logger.info('SocialHub startup')

    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    mail.init_app(app)
    migrate.init_app(app, db)
    cache.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)
    socketio.init_app(app, cors_allowed_origins="*")

    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Please log in to access this page.'
    login_manager.login_message_category = 'info'

    # Create upload directory
    os.makedirs(os.path.join(app.root_path, app.config['UPLOAD_FOLDER']), exist_ok=True)

    # Register blueprints
    from flaskr.main import bp as main_bp
    from flaskr.auth import bp as auth_bp
    from flaskr.blog import bp as blog_bp
    from flaskr.comments import bp as comments_bp
    from flaskr.search import bp as search_bp
    from flaskr.admin import bp as admin_bp
    from flaskr.messages import bp as messages_bp
    from flaskr.errors import bp as errors_bp
    from flaskr.analytics import bp as analytics_bp
    from flaskr.mentions import bp as mentions_bp
    from flaskr.oauth import bp as oauth_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(blog_bp, url_prefix='/blog')
    app.register_blueprint(comments_bp, url_prefix='/comments')
    app.register_blueprint(search_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(messages_bp, url_prefix='/messages')
    app.register_blueprint(errors_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(mentions_bp)
    app.register_blueprint(oauth_bp)

    # Import models to ensure they're registered
    from flaskr import models

    # Register Jinja2 filters
    from flaskr.mentions import render_mentions
    import markdown as md
    import bleach

    @app.template_filter('render_mentions')
    def mentions_filter(text):
        if not text:
            return ''
        return render_mentions(text)

    @app.template_filter('markdown')
    def markdown_filter(text):
        if not text:
            return ''
        # Convert markdown to HTML
        html = md.markdown(text, extensions=['extra', 'codehilite', 'toc', 'nl2br'])
        # Sanitize but allow safe HTML tags
        allowed_tags = [
            'p', 'br', 'strong', 'em', 'u', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
            'ul', 'ol', 'li', 'blockquote', 'code', 'pre', 'a', 'img', 'table',
            'thead', 'tbody', 'tr', 'th', 'td', 'hr', 'div', 'span', 'del', 'sup', 'sub'
        ]
        allowed_attrs = {
            'a': ['href', 'title', 'target', 'rel'],
            'img': ['src', 'alt', 'title', 'width', 'height'],
            'code': ['class'],
            'div': ['class'],
            'span': ['class'],
            'pre': ['class'],
        }
        clean_html = bleach.clean(html, tags=allowed_tags, attributes=allowed_attrs)
        return clean_html

    # Health check endpoint
    @app.route('/health')
    @limiter.exempt
    def health_check():
        return jsonify({
            'status': 'healthy',
            'timestamp': datetime.utcnow().isoformat()
        })
    
    # Context processor for notifications
    @app.context_processor
    def inject_notifications():
        from flask_login import current_user
        if current_user.is_authenticated:
            from flaskr.models import Notification, Message
            unread_count = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
            unread_messages = Message.query.filter_by(recipient_id=current_user.id, is_read=False).count()
            return {
                'unread_notifications': unread_count,
                'unread_messages': unread_messages
            }
        return {
            'unread_notifications': 0,
            'unread_messages': 0
        }
    
    # Update user activity
    @app.before_request
    def update_last_seen():
        from flask_login import current_user
        if current_user.is_authenticated:
            current_user.last_seen = datetime.utcnow()
            current_user.is_online = True
            db.session.commit()

    # SocketIO events
    @socketio.on('connect')
    def handle_connect():
        from flask_login import current_user
        if current_user.is_authenticated:
            from flask_socketio import join_room
            join_room(f'user_{current_user.id}')

    return app
