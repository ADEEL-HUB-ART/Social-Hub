import os
from flask import Blueprint, render_template, redirect, url_for, flash, request, abort, session, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from flaskr import db, csrf
from flaskr.models import User, Post, Block
from flaskr.forms import LoginForm, RegistrationForm, ProfileForm
from flaskr.email_utils import send_otp_email, verify_otp
from flaskr.notifications import create_notification

bp = Blueprint('auth', __name__)

@bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and user.check_password(form.password.data):
            login_user(user, remember=form.remember_me.data)
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('main.index'))
        flash('Invalid username or password', 'danger')
    return render_template('auth/login.html', form=form)

@bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    
    form = RegistrationForm()
    if form.validate_on_submit():
        role = request.form.get('role', 'user')
        
        if role in ['editor', 'admin']:
            session['pending_registration'] = {
                'username': form.username.data,
                'email': form.email.data,
                'first_name': form.first_name.data,
                'last_name': form.last_name.data,
                'password': form.password.data,
                'role': role
            }
            try:
                send_otp_email(form.email.data, 'registration')
                flash('OTP sent to your email. Please verify to complete registration.', 'info')
                return redirect(url_for('auth.verify_registration_otp'))
            except Exception as e:
                flash('Error sending OTP. Please try again.', 'danger')
                return render_template('auth/register.html', form=form)
        
        user = User(
            username=form.username.data,
            email=form.email.data,
            first_name=form.first_name.data,
            last_name=form.last_name.data,
            role=role
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('auth.login'))
    return render_template('auth/register.html', form=form)

@bp.route('/logout')
@login_required
def logout():
    current_user.is_online = False
    db.session.commit()
    logout_user()
    return redirect(url_for('main.index'))

@bp.route('/verify-registration-otp', methods=['GET', 'POST'])
def verify_registration_otp():
    if 'pending_registration' not in session:
        flash('No pending registration found.', 'warning')
        return redirect(url_for('auth.register'))
    
    if request.method == 'POST':
        otp_code = request.form.get('otp')
        reg_data = session['pending_registration']
        
        if verify_otp(reg_data['email'], otp_code, 'registration'):
            user = User(
                username=reg_data['username'],
                email=reg_data['email'],
                first_name=reg_data['first_name'],
                last_name=reg_data['last_name'],
                role=reg_data['role']
            )
            user.set_password(reg_data['password'])
            db.session.add(user)
            db.session.commit()
            session.pop('pending_registration')
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('auth.login'))
        else:
            flash('Invalid or expired OTP. Please try again.', 'danger')
    
    return render_template('auth/verify_otp.html', purpose='registration')

@bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        email = request.form.get('email')
        user = User.query.filter_by(email=email).first()
        
        if user:
            try:
                send_otp_email(email, 'password_reset')
                session['reset_email'] = email
                flash('OTP sent to your email.', 'info')
                return redirect(url_for('auth.verify_reset_otp'))
            except:
                flash('Error sending OTP. Please try again.', 'danger')
        else:
            flash('Email not found.', 'danger')
    
    return render_template('auth/forgot_password.html')

@bp.route('/verify-reset-otp', methods=['GET', 'POST'])
def verify_reset_otp():
    if 'reset_email' not in session:
        return redirect(url_for('auth.forgot_password'))
    
    if request.method == 'POST':
        otp_code = request.form.get('otp')
        
        if verify_otp(session['reset_email'], otp_code, 'password_reset'):
            session['otp_verified'] = True
            return redirect(url_for('auth.reset_password'))
        else:
            flash('Invalid or expired OTP.', 'danger')
    
    return render_template('auth/verify_otp.html', purpose='password_reset')

@bp.route('/reset-password', methods=['GET', 'POST'])
def reset_password():
    if 'reset_email' not in session or not session.get('otp_verified'):
        return redirect(url_for('auth.forgot_password'))
    
    if request.method == 'POST':
        password = request.form.get('password')
        password2 = request.form.get('password2')
        
        if password != password2:
            flash('Passwords do not match.', 'danger')
        elif len(password) < 6:
            flash('Password must be at least 6 characters.', 'danger')
        else:
            user = User.query.filter_by(email=session['reset_email']).first()
            user.set_password(password)
            db.session.commit()
            session.pop('reset_email')
            session.pop('otp_verified')
            flash('Password reset successful! Please log in.', 'success')
            return redirect(url_for('auth.login'))
    
    return render_template('auth/reset_password.html')

@bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    form = ProfileForm()
    if form.validate_on_submit():
        current_user.first_name = form.first_name.data
        current_user.last_name = form.last_name.data
        current_user.bio = form.bio.data
        current_user.newsletter_enabled = form.newsletter_enabled.data

        if form.avatar.data:
            filename = secure_filename(form.avatar.data.filename)
            form.avatar.data.save(os.path.join('flaskr/static/uploads', filename))
            current_user.avatar = filename

        if form.cover_photo.data:
            filename = secure_filename(form.cover_photo.data.filename)
            form.cover_photo.data.save(os.path.join('flaskr/static/uploads', filename))
            current_user.cover_photo = filename
            
        db.session.commit()
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('auth.profile'))
    
    form.first_name.data = current_user.first_name
    form.last_name.data = current_user.last_name
    form.bio.data = current_user.bio
    form.newsletter_enabled.data = current_user.newsletter_enabled

    return render_template('auth/profile.html', form=form)

@bp.route('/user/<username>')
def user_profile(username):
    """View public user profile"""
    user = User.query.filter_by(username=username).first_or_404()
    page = request.args.get('page', 1, type=int)

    posts = Post.query.filter_by(user_id=user.id, published=True)\
        .order_by(Post.created_at.desc())\
        .paginate(page=page, per_page=6, error_out=False)

    total_views = sum(post.views for post in user.posts if post.published)
    total_likes = sum(post.get_like_count() for post in user.posts if post.published)

    friend_status = 'none'
    req_sender_id = None
    if current_user.is_authenticated:
        friend_status, req_sender_id = current_user.get_friend_request_status(user)

    return render_template('auth/user_profile.html', 
                         user=user, posts=posts,
                         total_views=total_views, total_likes=total_likes,
                         friend_status=friend_status, req_sender_id=req_sender_id)

@bp.route('/user/<int:user_id>/follow', methods=['POST'])
@login_required
def follow_user(user_id):
    user = User.query.get_or_404(user_id)
    if user == current_user:
        flash('You cannot follow yourself!', 'warning')
    elif current_user.is_following(user):
        current_user.unfollow(user)
        db.session.commit()
        flash(f'You unfollowed {user.username}', 'info')
    else:
        current_user.follow(user)
        db.session.commit()
        create_notification(user.id, current_user.id, 'follow')
        flash(f'You are now following {user.username}!', 'success')
    return redirect(url_for('auth.user_profile', username=user.username))

@bp.route('/following')
@login_required
def following():
    page = request.args.get('page', 1, type=int)
    users = current_user.following.paginate(page=page, per_page=20, error_out=False)
    return render_template('auth/following.html', users=users)

@bp.route('/followers')
@login_required
def followers():
    page = request.args.get('page', 1, type=int)
    users = current_user.followers.paginate(page=page, per_page=20, error_out=False)
    return render_template('auth/followers.html', users=users)

@bp.route('/user/<username>/followers')
def user_followers(username):
    user = User.query.filter_by(username=username).first_or_404()
    page = request.args.get('page', 1, type=int)
    users = user.followers.paginate(page=page, per_page=20, error_out=False)
    return render_template('auth/user_followers.html', profile_user=user, users=users)

@bp.route('/user/<username>/following')
def user_following(username):
    user = User.query.filter_by(username=username).first_or_404()
    page = request.args.get('page', 1, type=int)
    users = user.following.paginate(page=page, per_page=20, error_out=False)
    return render_template('auth/user_following.html', profile_user=user, users=users)

@bp.route('/notifications')
@login_required
def notifications():
    page = request.args.get('page', 1, type=int)
    from flaskr.models import Notification
    notifications = Notification.query.filter_by(user_id=current_user.id)\
        .order_by(Notification.created_at.desc())\
        .paginate(page=page, per_page=20, error_out=False)
    
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update({'is_read': True})
    db.session.commit()
    
    return render_template('auth/notifications.html', notifications=notifications)


# ============ FRIENDS ============

from flaskr.models import FriendRequest, friendships

@bp.route('/user/<int:user_id>/add_friend', methods=['POST'])
@login_required
@csrf.exempt
def add_friend(user_id):
    """Send a friend request to a user"""
    user = User.query.get_or_404(user_id)
    if user == current_user:
        return jsonify({'success': False, 'error': 'Cannot add yourself as a friend'})
        
    status, _ = current_user.get_friend_request_status(user)
    if status != 'none':
        return jsonify({'success': False, 'error': f'Request already {status}'})
        
    req = FriendRequest(sender_id=current_user.id, receiver_id=user.id)
    db.session.add(req)
    db.session.commit()
    create_notification(user.id, current_user.id, 'follow', post_id=None) # Using follow icon for now, could be 'friend_request'
    
    return jsonify({'success': True, 'status': 'pending'})

@bp.route('/user/<int:user_id>/accept_friend', methods=['POST'])
@login_required
@csrf.exempt
def accept_friend(user_id):
    """Accept a friend request"""
    user = User.query.get_or_404(user_id)
    req = FriendRequest.query.filter_by(sender_id=user.id, receiver_id=current_user.id, status='pending').first()
    
    if not req:
        return jsonify({'success': False, 'error': 'No pending request found'})
        
    req.status = 'accepted'
    # Add to both friends lists
    if not current_user.is_friend(user):
        current_user.friends.append(user)
    if not user.is_friend(current_user):
        user.friends.append(current_user)
        
    # Also follow each other automatically if not already
    if not current_user.is_following(user):
        current_user.follow(user)
    if not user.is_following(current_user):
        user.follow(current_user)
        
    db.session.commit()
    create_notification(user.id, current_user.id, 'follow') # Notify acceptance
    
    return jsonify({'success': True, 'status': 'accepted'})

@bp.route('/user/<int:user_id>/decline_friend', methods=['POST'])
@login_required
@csrf.exempt
def decline_friend(user_id):
    """Decline or cancel a friend request"""
    user = User.query.get_or_404(user_id)
    
    # Could be sender canceling or receiver declining
    req = FriendRequest.query.filter(
        ((FriendRequest.sender_id == current_user.id) & (FriendRequest.receiver_id == user.id)) |
        ((FriendRequest.sender_id == user.id) & (FriendRequest.receiver_id == current_user.id))
    ).filter_by(status='pending').first()
    
    if not req:
        return jsonify({'success': False, 'error': 'No pending request found'})
        
    db.session.delete(req) # Just delete it so they can request again later
    db.session.commit()
    
    return jsonify({'success': True, 'status': 'none'})

@bp.route('/user/<int:user_id>/remove_friend', methods=['POST'])
@login_required
@csrf.exempt
def remove_friend(user_id):
    """Remove a friend"""
    user = User.query.get_or_404(user_id)
    
    if current_user.is_friend(user):
        current_user.friends.remove(user)
    if user.is_friend(current_user):
        user.friends.remove(current_user)
        
    # Also delete any friend requests between them
    requests = FriendRequest.query.filter(
        ((FriendRequest.sender_id == current_user.id) & (FriendRequest.receiver_id == user.id)) |
        ((FriendRequest.sender_id == user.id) & (FriendRequest.receiver_id == current_user.id))
    ).all()
    for req in requests:
        db.session.delete(req)
        
    db.session.commit()
    
    return jsonify({'success': True, 'status': 'none'})

@bp.route('/friends')
@login_required
def friends_list():
    """View friends and pending requests"""
    friends = current_user.friends.all()
    
    requests_received = FriendRequest.query.filter_by(receiver_id=current_user.id, status='pending').all()
    requests_sent = FriendRequest.query.filter_by(sender_id=current_user.id, status='pending').all()
    
    return render_template('auth/friends.html', 
                         friends=friends, 
                         requests_received=requests_received,
                         requests_sent=requests_sent)


# ============ BLOCKING ============

@bp.route('/user/<int:user_id>/block', methods=['POST'])
@login_required
@csrf.exempt
def block_user(user_id):
    """Block or unblock a user"""
    user = User.query.get_or_404(user_id)
    
    if user.id == current_user.id:
        return jsonify({'success': False, 'error': 'Cannot block yourself'}), 400
    
    existing = Block.query.filter_by(blocker_id=current_user.id, blocked_id=user_id).first()
    
    if existing:
        db.session.delete(existing)
        db.session.commit()
        blocked = False
    else:
        block = Block(blocker_id=current_user.id, blocked_id=user_id)
        db.session.add(block)
        if current_user.is_following(user):
            current_user.unfollow(user)
        if user.is_following(current_user):
            user.unfollow(current_user)
        db.session.commit()
        blocked = True
    
    return jsonify({'success': True, 'blocked': blocked})


# ============ ACCOUNT DELETION ============

@bp.route('/delete-account', methods=['GET', 'POST'])
@login_required
def delete_account():
    """Delete user account permanently"""
    if request.method == 'POST':
        password = request.form.get('password', '')
        
        if not current_user.check_password(password):
            flash('Incorrect password. Account not deleted.', 'danger')
            return render_template('auth/delete_account.html')
        
        user_id = current_user.id
        logout_user()
        
        user = User.query.get(user_id)
        if user:
            Block.query.filter(
                (Block.blocker_id == user_id) | (Block.blocked_id == user_id)
            ).delete(synchronize_session=False)
            db.session.delete(user)
            db.session.commit()
        
        flash('Your account has been permanently deleted.', 'info')
        return redirect(url_for('main.index'))
    
    return render_template('auth/delete_account.html')
