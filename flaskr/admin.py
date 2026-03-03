from flask import Blueprint, render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user
from flaskr import db
from flaskr.models import User, Post, Comment, Category, Tag
from sqlalchemy import func

bp = Blueprint('admin', __name__, url_prefix='/admin')

def admin_required(f):
    """Decorator to require admin access"""
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            abort(403)
        return f(*args, **kwargs)
    return decorated_function

@bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    """Main admin dashboard with statistics"""
    stats = {
        'total_users': User.query.count(),
        'active_users': User.query.filter_by(is_active=True).count(),
        'total_posts': Post.query.count(),
        'published_posts': Post.query.filter_by(published=True).count(),
        'draft_posts': Post.query.filter_by(published=False).count(),
        'total_comments': Comment.query.count(),
        'pending_comments': Comment.query.filter_by(is_approved=False).count(),
        'total_categories': Category.query.count(),
        'total_tags': Tag.query.count(),
    }

    # Get recent posts
    recent_posts = Post.query.order_by(Post.created_at.desc()).limit(5).all()

    # Get recent comments
    recent_comments = Comment.query.order_by(Comment.created_at.desc()).limit(5).all()

    # Get recent users
    recent_users = User.query.order_by(User.created_at.desc()).limit(5).all()

    # Get top posts by views
    top_posts = Post.query.filter_by(published=True).order_by(Post.views.desc()).limit(5).all()

    # Calculate total views
    total_views = db.session.query(func.sum(Post.views)).scalar() or 0

    return render_template('admin/dashboard.html',
                         stats=stats,
                         recent_posts=recent_posts,
                         recent_comments=recent_comments,
                         recent_users=recent_users,
                         top_posts=top_posts,
                         total_views=total_views)

@bp.route('/users')
@login_required
@admin_required
def manage_users():
    """Manage users"""
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')

    query = User.query
    if search:
        query = query.filter(
            User.username.ilike(f'%{search}%') |
            User.email.ilike(f'%{search}%') |
            User.first_name.ilike(f'%{search}%')
        )

    users = query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )

    return render_template('admin/users.html', users=users, search=search)

@bp.route('/user/<int:user_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_user(user_id):
    """Edit user details"""
    user = User.query.get_or_404(user_id)

    if request.method == 'POST':
        user.first_name = request.form.get('first_name')
        user.last_name = request.form.get('last_name')
        user.email = request.form.get('email')
        user.role = request.form.get('role')
        user.is_active = request.form.get('is_active') == 'on'

        db.session.commit()
        flash('User updated successfully!', 'success')
        return redirect(url_for('admin.manage_users'))

    return render_template('admin/edit_user.html', user=user)

@bp.route('/user/<int:user_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_user(user_id):
    """Delete a user"""
    if user_id == current_user.id:
        flash('You cannot delete your own account!', 'danger')
        return redirect(url_for('admin.manage_users'))

    user = User.query.get_or_404(user_id)
    db.session.delete(user)
    db.session.commit()

    flash('User deleted successfully!', 'success')
    return redirect(url_for('admin.manage_users'))

@bp.route('/comments')
@login_required
@admin_required
def manage_comments():
    """Moderate comments"""
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', 'all')

    query = Comment.query
    if status == 'pending':
        query = query.filter_by(is_approved=False)
    elif status == 'approved':
        query = query.filter_by(is_approved=True)

    comments = query.order_by(Comment.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )

    return render_template('admin/comments.html', comments=comments, status=status)

@bp.route('/comment/<int:comment_id>/approve', methods=['POST'])
@login_required
@admin_required
def approve_comment(comment_id):
    """Approve a comment"""
    comment = Comment.query.get_or_404(comment_id)
    comment.is_approved = True
    db.session.commit()

    flash('Comment approved!', 'success')
    return redirect(request.referrer or url_for('admin.manage_comments'))

@bp.route('/comment/<int:comment_id>/reject', methods=['POST'])
@login_required
@admin_required
def reject_comment(comment_id):
    """Reject/delete a comment"""
    comment = Comment.query.get_or_404(comment_id)
    db.session.delete(comment)
    db.session.commit()

    flash('Comment rejected!', 'success')
    return redirect(request.referrer or url_for('admin.manage_comments'))

@bp.route('/posts')
@login_required
@admin_required
def manage_posts():
    """Manage all posts"""
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', 'all')

    query = Post.query
    if status == 'published':
        query = query.filter_by(published=True)
    elif status == 'draft':
        query = query.filter_by(published=False)

    posts = query.order_by(Post.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )

    return render_template('admin/posts.html', posts=posts, status=status)

@bp.route('/post/<int:post_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_post(post_id):
    """Delete a post"""
    post = Post.query.get_or_404(post_id)

    # Check if user is author or admin
    if post.author != current_user and not current_user.is_admin:
        abort(403)

    db.session.delete(post)
    db.session.commit()

    flash('Post deleted successfully!', 'success')
    return redirect(url_for('admin.manage_posts'))

@bp.route('/categories')
@login_required
@admin_required
def manage_categories():
    """Manage categories"""
    categories = Category.query.all()
    return render_template('admin/categories.html', categories=categories)

@bp.route('/category/create', methods=['POST'])
@login_required
@admin_required
def create_category():
    """Create a new category"""
    name = request.form.get('name', '').strip()
    description = request.form.get('description', '')

    if not name:
        flash('Category name is required!', 'danger')
        return redirect(url_for('admin.manage_categories'))

    # Generate slug from name
    slug = name.lower().replace(' ', '-')

    category = Category(name=name, slug=slug, description=description)
    db.session.add(category)
    db.session.commit()

    flash('Category created successfully!', 'success')
    return redirect(url_for('admin.manage_categories'))

@bp.route('/category/<int:category_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_category(category_id):
    """Delete a category"""
    category = Category.query.get_or_404(category_id)

    # Check if category has posts
    if category.posts:
        flash('Cannot delete category with posts!', 'danger')
        return redirect(url_for('admin.manage_categories'))

    db.session.delete(category)
    db.session.commit()

    flash('Category deleted successfully!', 'success')
    return redirect(url_for('admin.manage_categories'))

@bp.route('/tags')
@login_required
@admin_required
def manage_tags():
    """Manage tags"""
    tags = Tag.query.all()
    return render_template('admin/tags.html', tags=tags)

@bp.route('/tag/create', methods=['POST'])
@login_required
@admin_required
def create_tag():
    """Create a new tag"""
    name = request.form.get('name', '').strip()

    if not name:
        flash('Tag name is required!', 'danger')
        return redirect(url_for('admin.manage_tags'))

    # Generate slug from name
    slug = name.lower().replace(' ', '-')

    tag = Tag(name=name, slug=slug)
    db.session.add(tag)
    db.session.commit()

    flash('Tag created successfully!', 'success')
    return redirect(url_for('admin.manage_tags'))

@bp.route('/tag/<int:tag_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_tag(tag_id):
    """Delete a tag"""
    tag = Tag.query.get_or_404(tag_id)
    db.session.delete(tag)
    db.session.commit()

    flash('Tag deleted successfully!', 'success')
    return redirect(url_for('admin.manage_tags'))

@bp.route('/analytics')
@login_required
@admin_required
def analytics():
    """View analytics"""
    # Get posts with most views
    top_posts = Post.query.filter_by(published=True).order_by(
        Post.views.desc()
    ).limit(10).all()

    # Get users with most posts
    top_authors = db.session.query(
        User, func.count(Post.id).label('post_count')
    ).join(Post).group_by(User.id).order_by(func.count(Post.id).desc()).limit(10).all()

    # Get categories with most posts
    top_categories = db.session.query(
        Category, func.count(Post.id).label('post_count')
    ).join(Post).group_by(Category.id).order_by(func.count(Post.id).desc()).limit(10).all()

    # Get total stats
    total_views = db.session.query(func.sum(Post.views)).scalar() or 0
    total_comments = Comment.query.count()
    avg_views = db.session.query(func.avg(Post.views)).scalar() or 0

    return render_template('admin/analytics.html',
                         top_posts=top_posts,
                         top_authors=top_authors,
                         top_categories=top_categories,
                         total_views=total_views,
                         total_comments=total_comments,
                         avg_views=int(avg_views))

