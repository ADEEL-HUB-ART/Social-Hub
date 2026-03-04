from datetime import datetime
import pytz
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from flaskr import db, login_manager

# Pakistan timezone
PKT = pytz.timezone('Asia/Karachi')

def get_pkt_time():
    return datetime.now(PKT)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Association tables for many-to-many relationships
post_tags = db.Table('post_tags',
    db.Column('post_id', db.Integer, db.ForeignKey('post.id'), primary_key=True),
    db.Column('tag_id', db.Integer, db.ForeignKey('tag.id'), primary_key=True)
)

user_followers = db.Table('user_followers',
    db.Column('follower_id', db.Integer, db.ForeignKey('user.id'), primary_key=True),
    db.Column('following_id', db.Integer, db.ForeignKey('user.id'), primary_key=True)
)

friendships = db.Table('friendships',
    db.Column('user_id', db.Integer, db.ForeignKey('user.id'), primary_key=True),
    db.Column('friend_id', db.Integer, db.ForeignKey('user.id'), primary_key=True)
)

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(120), nullable=False)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    bio = db.Column(db.Text)
    avatar = db.Column(db.String(200), default='default.jpg')
    cover_photo = db.Column(db.String(200), default='')
    role = db.Column(db.String(20), default='user')  # 'admin', 'editor', or 'user'
    created_at = db.Column(db.DateTime, default=get_pkt_time, index=True)
    last_seen = db.Column(db.DateTime, default=get_pkt_time)
    is_online = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)
    newsletter_enabled = db.Column(db.Boolean, default=True)

    # Relationships
    posts = db.relationship('Post', backref='author', lazy=True, cascade='all, delete-orphan')
    comments = db.relationship('Comment', backref='author', lazy=True, cascade='all, delete-orphan')
    stories = db.relationship('Story', lazy='dynamic', cascade='all, delete-orphan')

    # Followers relationship
    following = db.relationship('User',
        secondary=user_followers,
        primaryjoin=id == user_followers.c.follower_id,
        secondaryjoin=id == user_followers.c.following_id,
        backref=db.backref('followers', lazy='dynamic'),
        lazy='dynamic'
    )

    # Friends relationship
    friends = db.relationship('User',
        secondary=friendships,
        primaryjoin=id == friendships.c.user_id,
        secondaryjoin=id == friendships.c.friend_id,
        backref=db.backref('friend_of', lazy='dynamic'),
        lazy='dynamic'
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"
    
    @property
    def is_admin(self):
        return self.role == 'admin'

    @property
    def is_editor(self):
        return self.role in ['admin', 'editor']

    def follow(self, user):
        if not self.is_following(user):
            self.following.append(user)

    def unfollow(self, user):
        if self.is_following(user):
            self.following.remove(user)

    def is_following(self, user):
        return self.following.filter(user_followers.c.following_id == user.id).count() > 0

    def get_follower_count(self):
        return self.followers.count()

    def get_following_count(self):
        return self.following.count()

    def has_blocked(self, user):
        """Check if this user has blocked the given user"""
        return Block.query.filter_by(blocker_id=self.id, blocked_id=user.id).first() is not None

    def is_blocked_by(self, user):
        """Check if this user is blocked by the given user"""
        return Block.query.filter_by(blocker_id=user.id, blocked_id=self.id).first() is not None

    # --- Friendship Methods ---
    def is_friend(self, user):
        return self.friends.filter(friendships.c.friend_id == user.id).count() > 0

    def get_friend_request_status(self, user):
        """Returns 'pending' if there's a pending request, 'accepted' if friends, 'none' otherwise. 
        Checks both directions. Returns (status, sender_id)."""
        if self.is_friend(user):
            return 'accepted', None
            
        req = FriendRequest.query.filter(
            ((FriendRequest.sender_id == self.id) & (FriendRequest.receiver_id == user.id)) |
            ((FriendRequest.sender_id == user.id) & (FriendRequest.receiver_id == self.id))
        ).filter_by(status='pending').first()
        
        if req:
            return 'pending', req.sender_id
            
        return 'none', None

class FriendRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    receiver_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    status = db.Column(db.String(20), default='pending') # pending, accepted, declined
    created_at = db.Column(db.DateTime, default=get_pkt_time)

    sender = db.relationship('User', foreign_keys=[sender_id], backref=db.backref('friend_requests_sent', lazy='dynamic', cascade='all, delete-orphan'))
    receiver = db.relationship('User', foreign_keys=[receiver_id], backref=db.backref('friend_requests_received', lazy='dynamic', cascade='all, delete-orphan'))

    def __repr__(self):
        return f'<FriendRequest {self.sender.username} -> {self.receiver.username} ({self.status})>'

class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(200), unique=True, nullable=False)
    content = db.Column(db.Text, nullable=False)
    excerpt = db.Column(db.String(300))
    featured_image = db.Column(db.String(200))
    featured_video = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=get_pkt_time, index=True)
    updated_at = db.Column(db.DateTime, default=get_pkt_time, onupdate=get_pkt_time)
    published_at = db.Column(db.DateTime, nullable=True)
    published = db.Column(db.Boolean, default=False, index=True)
    views = db.Column(db.Integer, default=0)
    reading_time = db.Column(db.Integer, default=5)  # in minutes
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'))

    # Relationships
    comments = db.relationship('Comment', backref='post', lazy=True, cascade='all, delete-orphan')
    tags = db.relationship('Tag', secondary=post_tags, backref=db.backref('posts', lazy='dynamic'))
    likes = db.relationship('PostLike', backref='post', lazy=True, cascade='all, delete-orphan')
    reactions = db.relationship('Reaction', backref='post', lazy=True, cascade='all, delete-orphan')
    bookmarks = db.relationship('Bookmark', backref='post', lazy=True, cascade='all, delete-orphan')

    def __repr__(self):
        return f'<Post {self.title}>'

    def calculate_reading_time(self):
        """Calculate reading time in minutes (avg 200 words per minute)"""
        word_count = len(self.content.split())
        self.reading_time = max(1, word_count // 200)
        return self.reading_time

    def get_comment_count(self):
        return sum(1 for comment in self.comments if comment.is_approved)
    
    def get_like_count(self):
        return len(self.likes)

    def get_reaction_counts(self):
        """Return dict of reaction_type: count"""
        counts = {}
        for r in self.reactions:
            counts[r.reaction_type] = counts.get(r.reaction_type, 0) + 1
        return counts

    def get_total_reactions(self):
        return len(self.reactions)

    def get_user_reaction(self, user):
        """Get the current user's reaction type, or None"""
        if not user.is_authenticated:
            return None
        r = Reaction.query.filter_by(post_id=self.id, user_id=user.id).first()
        return r.reaction_type if r else None
    
    def is_liked_by(self, user):
        if not user.is_authenticated:
            return False
        return PostLike.query.filter_by(post_id=self.id, user_id=user.id).first() is not None

    def is_bookmarked_by(self, user):
        if not user.is_authenticated:
            return False
        return Bookmark.query.filter_by(post_id=self.id, user_id=user.id).first() is not None

    def get_share_count(self):
        return len(self.shares) if self.shares else 0

    def is_shared_by(self, user):
        if not user.is_authenticated:
            return False
        from flaskr.models import SharedPost
        return SharedPost.query.filter_by(original_post_id=self.id, user_id=user.id).first() is not None

class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=get_pkt_time, index=True)
    updated_at = db.Column(db.DateTime, default=get_pkt_time, onupdate=get_pkt_time)
    is_approved = db.Column(db.Boolean, default=True)

    # Foreign keys
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    post_id = db.Column(db.Integer, db.ForeignKey('post.id'), nullable=False, index=True)
    parent_comment_id = db.Column(db.Integer, db.ForeignKey('comment.id'), nullable=True)

    # Relationships
    replies = db.relationship(
        'Comment',
        backref=db.backref('parent', remote_side=[id]),
        cascade='all, delete-orphan'
    )
    likes = db.relationship('CommentLike', backref='comment', lazy=True, cascade='all, delete-orphan')

    def __repr__(self):
        return f'<Comment {self.id} by {self.author.username}>'

    def get_like_count(self):
        return len(self.likes)

    def is_liked_by(self, user):
        return CommentLike.query.filter_by(user_id=user.id, comment_id=self.id).first() is not None

class CommentLike(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    comment_id = db.Column(db.Integer, db.ForeignKey('comment.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=get_pkt_time)

    user = db.relationship('User', backref='comment_likes')

class Tag(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    slug = db.Column(db.String(50), unique=True, nullable=False)

    def __repr__(self):
        return f'<Tag {self.name}>'

class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    slug = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text)
    posts = db.relationship('Post', backref='category', lazy=True)

class PostLike(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=get_pkt_time)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    post_id = db.Column(db.Integer, db.ForeignKey('post.id'), nullable=False, index=True)
    user = db.relationship('User', backref='post_likes')

class PostView(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=get_pkt_time)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    post_id = db.Column(db.Integer, db.ForeignKey('post.id'), nullable=False, index=True)
    ip_address = db.Column(db.String(50))
    user = db.relationship('User', backref='post_views')

class OTP(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), nullable=False, index=True)
    otp_code = db.Column(db.String(6), nullable=False)
    purpose = db.Column(db.String(20), nullable=False)
    created_at = db.Column(db.DateTime, default=get_pkt_time)
    expires_at = db.Column(db.DateTime, nullable=False)
    is_used = db.Column(db.Boolean, default=False)

class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    actor_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    type = db.Column(db.String(20), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey('post.id'), nullable=True)
    comment_id = db.Column(db.Integer, db.ForeignKey('comment.id'), nullable=True)
    is_read = db.Column(db.Boolean, default=False, index=True)
    created_at = db.Column(db.DateTime, default=get_pkt_time, index=True)
    
    user = db.relationship('User', foreign_keys=[user_id], backref='notifications')
    actor = db.relationship('User', foreign_keys=[actor_id])
    post = db.relationship('Post', backref='notifications')
    comment = db.relationship('Comment', backref='notifications')

class Story(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    file_path = db.Column(db.String(255), nullable=False)
    file_type = db.Column(db.String(10), nullable=False)
    created_at = db.Column(db.DateTime, default=get_pkt_time)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    recipient_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    content = db.Column(db.Text, nullable=True)
    image_path = db.Column(db.String(255), nullable=True)
    post_id = db.Column(db.Integer, db.ForeignKey('post.id'), nullable=True)
    is_read = db.Column(db.Boolean, default=False, index=True)
    is_edited = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=get_pkt_time, index=True)
    updated_at = db.Column(db.DateTime, default=get_pkt_time, onupdate=get_pkt_time)
    
    sender = db.relationship('User', foreign_keys=[sender_id], backref='sent_messages')
    recipient = db.relationship('User', foreign_keys=[recipient_id], backref='received_messages')
    shared_post = db.relationship('Post', backref='shared_in_messages')


# ============ NEW MODELS ============

class Reaction(db.Model):
    """Emoji reactions on posts (like, love, haha, wow, sad, angry)"""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    post_id = db.Column(db.Integer, db.ForeignKey('post.id'), nullable=False, index=True)
    reaction_type = db.Column(db.String(10), nullable=False, default='like')  # like, love, haha, wow, sad, angry
    created_at = db.Column(db.DateTime, default=get_pkt_time)

    user = db.relationship('User', backref='reactions')

    __table_args__ = (
        db.UniqueConstraint('user_id', 'post_id', name='unique_user_post_reaction'),
    )


class Bookmark(db.Model):
    """Saved/bookmarked posts"""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    post_id = db.Column(db.Integer, db.ForeignKey('post.id'), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=get_pkt_time)

    user = db.relationship('User', backref='bookmarks')

    __table_args__ = (
        db.UniqueConstraint('user_id', 'post_id', name='unique_user_post_bookmark'),
    )


class Block(db.Model):
    """User blocking"""
    id = db.Column(db.Integer, primary_key=True)
    blocker_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    blocked_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=get_pkt_time)

    blocker = db.relationship('User', foreign_keys=[blocker_id], backref='blocks_made')
    blocked = db.relationship('User', foreign_keys=[blocked_id], backref='blocks_received')

    __table_args__ = (
        db.UniqueConstraint('blocker_id', 'blocked_id', name='unique_block'),
    )


class Report(db.Model):
    """Content reports (posts, comments, users)"""
    id = db.Column(db.Integer, primary_key=True)
    reporter_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    report_type = db.Column(db.String(20), nullable=False)  # 'post', 'comment', 'user'
    target_id = db.Column(db.Integer, nullable=False)  # ID of the reported item
    reason = db.Column(db.String(50), nullable=False)  # spam, harassment, hate_speech, violence, other
    description = db.Column(db.Text)
    status = db.Column(db.String(20), default='pending')  # pending, reviewed, resolved, dismissed
    created_at = db.Column(db.DateTime, default=get_pkt_time, index=True)
    resolved_at = db.Column(db.DateTime, nullable=True)

    reporter = db.relationship('User', foreign_keys=[reporter_id], backref='reports_made')


# ============ PRO FEATURE MODELS ============

class SharedPost(db.Model):
    """Reposted/shared posts"""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    original_post_id = db.Column(db.Integer, db.ForeignKey('post.id'), nullable=False, index=True)
    comment = db.Column(db.Text, nullable=True)  # Optional commentary when sharing
    created_at = db.Column(db.DateTime, default=get_pkt_time, index=True)

    user = db.relationship('User', backref='shared_posts')
    original_post = db.relationship('Post', backref=db.backref('shares', lazy=True, cascade='all, delete-orphan'))


class PostImage(db.Model):
    """Multiple images per post (gallery)"""
    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey('post.id'), nullable=False, index=True)
    image_path = db.Column(db.String(255), nullable=False)
    caption = db.Column(db.String(300), nullable=True)
    order = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=get_pkt_time)

    post = db.relationship('Post', backref=db.backref('images', lazy=True, cascade='all, delete-orphan', order_by='PostImage.order'))


# Group chat association table
group_members = db.Table('group_members',
    db.Column('group_id', db.Integer, db.ForeignKey('group_chat.id'), primary_key=True),
    db.Column('user_id', db.Integer, db.ForeignKey('user.id'), primary_key=True),
    db.Column('role', db.String(20), default='member'),  # admin, member
    db.Column('joined_at', db.DateTime, default=get_pkt_time)
)


class GroupChat(db.Model):
    """Group chat rooms"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    avatar = db.Column(db.String(255), default='group_default.png')
    creator_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=get_pkt_time)

    creator = db.relationship('User', backref='created_groups')
    members = db.relationship('User', secondary=group_members, backref=db.backref('groups', lazy='dynamic'))
    messages = db.relationship('GroupMessage', backref='group', lazy='dynamic', cascade='all, delete-orphan')


class GroupMessage(db.Model):
    """Messages in group chats"""
    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey('group_chat.id'), nullable=False, index=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    content = db.Column(db.Text, nullable=True)
    image_path = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=get_pkt_time, index=True)

    sender = db.relationship('User', backref='group_messages')


class OAuth(db.Model):
    """Social login OAuth accounts"""
    id = db.Column(db.Integer, primary_key=True)
    provider = db.Column(db.String(50), nullable=False)  # 'google', 'github'
    provider_user_id = db.Column(db.String(255), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=get_pkt_time)

    user = db.relationship('User', backref='oauth_accounts')

    __table_args__ = (
        db.UniqueConstraint('provider', 'provider_user_id', name='unique_oauth_provider_user'),
    )
