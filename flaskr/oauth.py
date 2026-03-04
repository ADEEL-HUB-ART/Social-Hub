import os
from flask import Blueprint, redirect, url_for, flash, session
from flask_login import login_user, current_user
from flaskr import db
from flaskr.models import User, OAuth as OAuthModel
from werkzeug.security import generate_password_hash
import secrets

bp = Blueprint('oauth', __name__, url_prefix='/oauth')


def _find_or_create_user(provider, provider_user_id, email, name=''):
    """Find existing OAuth user or create a new one."""
    # Check if OAuth link already exists
    oauth = OAuthModel.query.filter_by(provider=provider, provider_user_id=str(provider_user_id)).first()
    if oauth:
        return oauth.user

    # Check if user with this email exists
    user = User.query.filter_by(email=email).first()
    if user:
        # Link the OAuth account
        oauth = OAuthModel(provider=provider, provider_user_id=str(provider_user_id), user_id=user.id)
        db.session.add(oauth)
        db.session.commit()
        return user

    # Create new user
    names = name.split(' ', 1) if name else ['User', '']
    first_name = names[0] or 'User'
    last_name = names[1] if len(names) > 1 else ''

    # Generate unique username from email
    base_username = email.split('@')[0][:15]
    username = base_username
    counter = 1
    while User.query.filter_by(username=username).first():
        username = f"{base_username}{counter}"
        counter += 1

    user = User(
        username=username,
        email=email,
        first_name=first_name,
        last_name=last_name,
        password_hash=generate_password_hash(secrets.token_hex(16)),
        is_active=True
    )
    db.session.add(user)
    db.session.commit()

    # Link OAuth
    oauth = OAuthModel(provider=provider, provider_user_id=str(provider_user_id), user_id=user.id)
    db.session.add(oauth)
    db.session.commit()

    return user


@bp.route('/google')
def google_login():
    """Redirect to Google OAuth."""
    from flask import current_app
    client_id = current_app.config.get('GOOGLE_OAUTH_CLIENT_ID')
    if not client_id:
        flash('Google login is not configured. Please set GOOGLE_OAUTH_CLIENT_ID in .env', 'warning')
        return redirect(url_for('auth.login'))

    # Build Google OAuth URL
    redirect_uri = url_for('oauth.google_callback', _external=True)
    scope = 'openid email profile'
    auth_url = (
        f'https://accounts.google.com/o/oauth2/v2/auth?'
        f'client_id={client_id}&'
        f'redirect_uri={redirect_uri}&'
        f'response_type=code&'
        f'scope={scope}'
    )
    return redirect(auth_url)


@bp.route('/google/callback')
def google_callback():
    """Handle Google OAuth callback."""
    from flask import current_app, request
    import requests

    code = request.args.get('code')
    if not code:
        flash('Google login failed. Please try again.', 'danger')
        return redirect(url_for('auth.login'))

    client_id = current_app.config.get('GOOGLE_OAUTH_CLIENT_ID')
    client_secret = current_app.config.get('GOOGLE_OAUTH_CLIENT_SECRET')
    redirect_uri = url_for('oauth.google_callback', _external=True)

    # Exchange code for token
    token_resp = requests.post('https://oauth2.googleapis.com/token', data={
        'code': code,
        'client_id': client_id,
        'client_secret': client_secret,
        'redirect_uri': redirect_uri,
        'grant_type': 'authorization_code'
    })

    if token_resp.status_code != 200:
        flash('Google login failed. Please try again.', 'danger')
        return redirect(url_for('auth.login'))

    token_data = token_resp.json()
    access_token = token_data.get('access_token')

    # Get user info
    user_resp = requests.get('https://www.googleapis.com/oauth2/v2/userinfo',
                             headers={'Authorization': f'Bearer {access_token}'})
    user_info = user_resp.json()

    email = user_info.get('email')
    name = user_info.get('name', '')
    google_id = user_info.get('id')

    if not email:
        flash('Could not get email from Google. Please try again.', 'danger')
        return redirect(url_for('auth.login'))

    user = _find_or_create_user('google', google_id, email, name)
    login_user(user, remember=True)
    flash(f'Welcome, {user.first_name}!', 'success')
    return redirect(url_for('main.index'))


@bp.route('/github')
def github_login():
    """Redirect to GitHub OAuth."""
    from flask import current_app
    client_id = current_app.config.get('GITHUB_OAUTH_CLIENT_ID')
    if not client_id:
        flash('GitHub login is not configured. Please set GITHUB_OAUTH_CLIENT_ID in .env', 'warning')
        return redirect(url_for('auth.login'))

    redirect_uri = url_for('oauth.github_callback', _external=True)
    scope = 'user:email'
    auth_url = (
        f'https://github.com/login/oauth/authorize?'
        f'client_id={client_id}&'
        f'redirect_uri={redirect_uri}&'
        f'scope={scope}'
    )
    return redirect(auth_url)


@bp.route('/github/callback')
def github_callback():
    """Handle GitHub OAuth callback."""
    from flask import current_app, request
    import requests

    code = request.args.get('code')
    if not code:
        flash('GitHub login failed. Please try again.', 'danger')
        return redirect(url_for('auth.login'))

    client_id = current_app.config.get('GITHUB_OAUTH_CLIENT_ID')
    client_secret = current_app.config.get('GITHUB_OAUTH_CLIENT_SECRET')

    # Exchange code for token
    token_resp = requests.post('https://github.com/login/oauth/access_token',
                               headers={'Accept': 'application/json'},
                               data={
                                   'client_id': client_id,
                                   'client_secret': client_secret,
                                   'code': code
                               })

    if token_resp.status_code != 200:
        flash('GitHub login failed. Please try again.', 'danger')
        return redirect(url_for('auth.login'))

    token_data = token_resp.json()
    access_token = token_data.get('access_token')

    # Get user info
    user_resp = requests.get('https://api.github.com/user',
                             headers={'Authorization': f'token {access_token}'})
    user_info = user_resp.json()

    # Get email (may need separate API call)
    email = user_info.get('email')
    if not email:
        emails_resp = requests.get('https://api.github.com/user/emails',
                                   headers={'Authorization': f'token {access_token}'})
        emails = emails_resp.json()
        for e in emails:
            if e.get('primary'):
                email = e.get('email')
                break

    github_id = user_info.get('id')
    name = user_info.get('name', user_info.get('login', ''))

    if not email:
        flash('Could not get email from GitHub. Please try again.', 'danger')
        return redirect(url_for('auth.login'))

    user = _find_or_create_user('github', github_id, email, name)
    login_user(user, remember=True)
    flash(f'Welcome, {user.first_name}!', 'success')
    return redirect(url_for('main.index'))
