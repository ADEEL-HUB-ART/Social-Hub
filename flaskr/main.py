from flask import Blueprint, render_template, request, flash, redirect, url_for, jsonify, current_app
from flask_login import current_user, login_required
from flask_mail import Message as MailMessage
from flaskr.models import Post, Category, Story, User, Bookmark
from flaskr import mail, db
from datetime import datetime
import os

bp = Blueprint('main', __name__)

@bp.route('/')
def index():
    page = request.args.get('page', 1, type=int)
    posts = Post.query.filter_by(published=True).order_by(Post.created_at.desc()).paginate(
        page=page, per_page=6, error_out=False)
    categories = Category.query.all()
    
    # Get recent active users for stories section
    recent_users = User.query.filter(
        User.id != (current_user.id if current_user.is_authenticated else 0)
    ).order_by(User.last_seen.desc()).limit(15).all()

    # Determine if current user already has an active story
    has_story = False
    latest_story_path = None
    if current_user.is_authenticated:
        active_stories = Story.query.filter(
            Story.user_id == current_user.id,
            Story.expires_at > datetime.utcnow()
        ).order_by(Story.created_at.desc()).all()
        if active_stories:
            has_story = True
            latest_story_path = active_stories[0].file_path
    
    return render_template(
        'index.html',
        posts=posts,
        categories=categories,
        recent_users=recent_users,
        now=datetime.utcnow(),
        has_story=has_story,
        latest_story_path=latest_story_path
    )

@bp.route('/videos')
def videos():
    """Videos page - show posts with videos"""
    video_posts = Post.query.filter(Post.featured_video.isnot(None)).filter_by(published=True).order_by(Post.created_at.desc()).all()
    return render_template('videos.html', posts=video_posts)

@bp.route('/friends')
def friends():
    """Friends page - show all users"""
    if current_user.is_authenticated:
        users = User.query.filter(User.id != current_user.id).all()
    else:
        users = User.query.all()
    return render_template('friends.html', users=users)

@bp.route('/api/posts')
def api_posts():
    """API endpoint for infinite scroll feed"""
    page = request.args.get('page', 1, type=int)
    
    posts_page = Post.query.filter_by(published=True).order_by(Post.created_at.desc()).paginate(
        page=page, per_page=6, error_out=False)
    
    posts_data = []
    for post in posts_page.items:
        posts_data.append({
            'id': post.id,
            'html': render_template('blog/_post_card.html', post=post) if os.path.exists(os.path.join(bp.root_path, 'templates', 'blog', '_post_card.html')) else None 
        })
        
    return jsonify({
        'posts': posts_data,
        'has_next': posts_page.has_next,
        'next_num': posts_page.next_num
    })

@bp.route('/bookmarks')
@login_required
def bookmarks():
    """View saved/bookmarked posts"""
    page = request.args.get('page', 1, type=int)
    bookmarked = Bookmark.query.filter_by(user_id=current_user.id)\
        .order_by(Bookmark.created_at.desc()).paginate(page=page, per_page=10, error_out=False)
    return render_template('bookmarks.html', bookmarks=bookmarked)

@bp.route('/upload-story', methods=['POST'])
@login_required
def upload_story():
    """Upload a story"""
    file = request.files.get('file')
    if not file or not file.filename:
        return jsonify({'success': False, 'error': 'No file'}), 400
    
    from werkzeug.utils import secure_filename
    import os, time
    from datetime import timedelta
    from flaskr.models import Story
    from flaskr import db
    
    ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else ''
    allowed = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'mp4', 'mov', 'avi'}
    
    if ext not in allowed:
        return jsonify({'success': False, 'error': 'Invalid file'}), 400
    
    filename = secure_filename(f"story_{current_user.id}_{int(time.time())}.{ext}")
    filepath = os.path.join('stories', filename)
    full_path = os.path.join(current_app.root_path, 'static', 'uploads', filepath)
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    file.save(full_path)
    
    # Save to database
    file_type = 'video' if ext in ['mp4', 'mov', 'avi'] else 'image'
    expires = datetime.utcnow() + timedelta(hours=24)
    
    story = Story(
        user_id=current_user.id,
        file_path=filepath,
        file_type=file_type,
        expires_at=expires
    )
    db.session.add(story)
    db.session.commit()
    
    return jsonify({'success': True})

@bp.route('/story/<int:user_id>')
def view_story(user_id):
    """View user's story"""
    from flaskr.models import Story, User
    user = User.query.get_or_404(user_id)
    
    # Get active stories (not expired)
    stories = Story.query.filter(
        Story.user_id == user_id,
        Story.expires_at > datetime.utcnow()
    ).order_by(Story.created_at.desc()).all()
    
    if not stories:
        # No story, redirect to profile
        return redirect(url_for('auth.user_profile', username=user.username))
    
    return render_template('story_viewer.html', user=user, stories=stories)

@bp.route('/about')
def about():
    return render_template('about.html')

@bp.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        subject = request.form.get('subject')
        message = request.form.get('message')
        
        if not all([name, email, subject, message]):
            flash('All fields are required.', 'danger')
            return render_template('contact.html')
        
        try:
            # Send email to admin
            from flask import current_app
            admin_email = current_app.config.get('MAIL_USERNAME')
            
            email_body = f'''New Contact Form Submission

From: {name}
Email: {email}
Subject: {subject}

Message:
{message}

---
You can reply directly to this email to respond to {name} at {email}
'''
            
            email_html = f'''
<html>
<body style="font-family: Arial, sans-serif; padding: 20px;">
    <h2 style="color: #333;">New Contact Form Submission</h2>
    <div style="background: #f5f5f5; padding: 15px; border-radius: 5px; margin: 20px 0;">
        <p><strong>From:</strong> {name}</p>
        <p><strong>Email:</strong> <a href="mailto:{email}">{email}</a></p>
        <p><strong>Subject:</strong> {subject}</p>
    </div>
    <div style="background: #fff; padding: 15px; border: 1px solid #ddd; border-radius: 5px;">
        <h3>Message:</h3>
        <p style="white-space: pre-wrap;">{message}</p>
    </div>
    <hr style="margin: 20px 0;">
    <p style="color: #666; font-size: 12px;">You can reply directly to this email to respond to {name}</p>
</body>
</html>
'''
            
            msg = MailMessage(
                subject=f'Contact Form: {subject}',
                sender=admin_email,
                recipients=[admin_email],
                reply_to=email,
                body=email_body,
                html=email_html
            )
            mail.send(msg)
            
            flash('Thank you for contacting us! We have received your message and will get back to you as soon as possible.', 'success')
            return redirect(url_for('main.contact'))
            
        except Exception as e:
            print(f"Contact form error: {str(e)}")  # Log the error
            flash('Error sending message. Please try again later.', 'danger')
            
    return render_template('contact.html')
