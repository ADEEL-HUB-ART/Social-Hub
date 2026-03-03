import os
from flask import Blueprint, render_template, redirect, url_for, flash, request, abort, session, jsonify
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from datetime import datetime
from flaskr import db, csrf
from flaskr.models import Post, Category, Tag, Comment, PostLike, PostView, CommentLike, Reaction, Bookmark, Report
from flaskr.forms import PostForm, CommentForm
from flaskr.notifications import create_notification

bp = Blueprint('blog', __name__)

@bp.route('/')
def index():
    page = request.args.get('page', 1, type=int)
    posts = Post.query.filter_by(published=True).order_by(Post.created_at.desc()).paginate(
        page=page, per_page=6, error_out=False)
    return render_template('blog/index.html', posts=posts)

@bp.route('/post/<int:id>')
def post(id):
    post = Post.query.get_or_404(id)
    if not post.published and post.author != current_user and not current_user.is_admin:
        abort(404)

    if current_user.is_authenticated:
        existing_view = PostView.query.filter_by(post_id=id, user_id=current_user.id).first()
        if not existing_view:
            new_view = PostView(post_id=id, user_id=current_user.id)
            db.session.add(new_view)
            post.views += 1
            db.session.commit()
    else:
        ip_address = request.remote_addr
        existing_view = PostView.query.filter_by(post_id=id, ip_address=ip_address).first()
        if not existing_view:
            new_view = PostView(post_id=id, ip_address=ip_address)
            db.session.add(new_view)
            post.views += 1
            db.session.commit()

    from sqlalchemy import and_
    comments = Comment.query.filter(and_(
        Comment.post_id == id,
        Comment.is_approved == True,
        Comment.parent_comment_id.is_(None)
    )).order_by(Comment.created_at.desc()).all()

    comment_form = CommentForm()

    return render_template('blog/post.html',
                         post=post,
                         comments=comments,
                         comment_form=comment_form)


@bp.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    if not current_user.is_editor:
        flash('Only editors and administrators can create posts.', 'danger')
        return redirect(url_for('blog.index'))

    form = PostForm()
    form.category.choices = [(0, 'Select a category')] + [(c.id, c.name) for c in Category.query.all()]
    form.tags.choices = [(t.id, t.name) for t in Tag.query.all()]

    if request.method == 'POST':
        content = request.form.get('content', '').strip()
        if not content:
            flash('Please write something for your post.', 'warning')
            return render_template('blog/create.html', form=form)

        title = request.form.get('title', '').strip()
        if not title:
            title = content[:50].strip()
            if len(content) > 50:
                title += '...'

        import time
        import re
        base_slug = re.sub(r'[^a-z0-9]+', '-', title.lower())[:100].strip('-')
        slug = f"{base_slug}-{int(time.time())}"

        post = Post(
            title=title,
            slug=slug,
            content=content,
            excerpt=request.form.get('excerpt', ''),
            published=True,
            published_at=datetime.utcnow(),
            author=current_user,
            category_id=None
        )

        if 'featured_image' in request.files:
            file = request.files['featured_image']
            if file and file.filename:
                filename = secure_filename(file.filename)
                file.save(os.path.join('flaskr/static/uploads', filename))
                post.featured_image = filename

        if 'featured_video' in request.files:
            file = request.files['featured_video']
            if file and file.filename:
                video_filename = secure_filename(file.filename)
                video_dir = os.path.join('flaskr/static/uploads/videos')
                os.makedirs(video_dir, exist_ok=True)
                file.save(os.path.join(video_dir, video_filename))
                post.featured_video = video_filename

        post.calculate_reading_time()

        db.session.add(post)
        db.session.commit()
        flash('Post created successfully!', 'success')
        return redirect(url_for('blog.post', id=post.id))

    return render_template('blog/create.html', form=form)

@bp.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit(id):
    post = Post.query.get_or_404(id)
    if not current_user.is_admin and post.author != current_user:
        abort(403)

    form = PostForm()
    form.category.choices = [(0, 'Select a category')] + [(c.id, c.name) for c in Category.query.all()]
    form.tags.choices = [(t.id, t.name) for t in Tag.query.all()]

    if form.validate_on_submit():
        post.title = form.title.data
        post.slug = form.title.data.lower().replace(' ', '-')
        post.content = form.content.data
        post.excerpt = form.excerpt.data
        post.published = form.published.data
        if form.published.data and not post.published_at:
            post.published_at = datetime.utcnow()
        post.category_id = form.category.data if form.category.data else None

        post.tags = []
        for tag_id in form.tags.data:
            tag = Tag.query.get(tag_id)
            if tag:
                post.tags.append(tag)

        if form.featured_image.data:
            filename = secure_filename(form.featured_image.data.filename)
            form.featured_image.data.save(os.path.join('flaskr/static/uploads', filename))
            post.featured_image = filename

        if form.featured_video.data:
            video_filename = secure_filename(form.featured_video.data.filename)
            video_dir = os.path.join('flaskr/static/uploads/videos')
            os.makedirs(video_dir, exist_ok=True)
            form.featured_video.data.save(os.path.join(video_dir, video_filename))
            post.featured_video = video_filename

        post.calculate_reading_time()

        db.session.commit()
        flash('Post updated successfully!', 'success')
        return redirect(url_for('blog.post', id=post.id))

    form.title.data = post.title
    form.content.data = post.content
    form.excerpt.data = post.excerpt
    form.published.data = post.published
    form.category.data = post.category_id
    form.tags.data = [t.id for t in post.tags]

    return render_template('blog/edit.html', form=form, post=post)

@bp.route('/delete/<int:id>')
@login_required
def delete(id):
    post = Post.query.get_or_404(id)
    if not current_user.is_admin and post.author != current_user:
        abort(403)

    db.session.delete(post)
    db.session.commit()
    flash('Post deleted successfully!', 'success')
    return redirect(url_for('blog.index'))

@bp.route('/category/<int:category_id>')
def category(category_id):
    """View all posts in a category"""
    category = Category.query.get_or_404(category_id)
    page = request.args.get('page', 1, type=int)

    posts = Post.query.filter_by(category_id=category_id, published=True)\
        .order_by(Post.created_at.desc())\
        .paginate(page=page, per_page=6, error_out=False)

    return render_template('blog/category.html', category=category, posts=posts)


# ============ LIKES ============

@bp.route('/post/<int:post_id>/like', methods=['POST'])
@login_required
@csrf.exempt
def like_post(post_id):
    post = Post.query.get_or_404(post_id)
    
    existing_like = PostLike.query.filter_by(post_id=post_id, user_id=current_user.id).first()
    
    if existing_like:
        db.session.delete(existing_like)
        db.session.commit()
        liked = False
    else:
        new_like = PostLike(post_id=post_id, user_id=current_user.id)
        db.session.add(new_like)
        db.session.commit()
        create_notification(post.user_id, current_user.id, 'like', post_id=post_id)
        liked = True
    
    return jsonify({'liked': liked, 'like_count': post.get_like_count()})


# ============ REACTIONS ============

@bp.route('/post/<int:post_id>/react', methods=['POST'])
@login_required
@csrf.exempt
def react_post(post_id):
    """Add, change, or remove an emoji reaction on a post"""
    post = Post.query.get_or_404(post_id)
    reaction_type = request.form.get('reaction_type', 'like')
    
    valid_types = ['like', 'love', 'haha', 'wow', 'sad', 'angry']
    if reaction_type not in valid_types:
        return jsonify({'success': False, 'error': 'Invalid reaction'}), 400
    
    existing = Reaction.query.filter_by(post_id=post_id, user_id=current_user.id).first()
    
    if existing:
        if existing.reaction_type == reaction_type:
            db.session.delete(existing)
            db.session.commit()
            current_reaction = None
        else:
            existing.reaction_type = reaction_type
            db.session.commit()
            current_reaction = reaction_type
    else:
        new_reaction = Reaction(post_id=post_id, user_id=current_user.id, reaction_type=reaction_type)
        db.session.add(new_reaction)
        db.session.commit()
        if post.user_id != current_user.id:
            create_notification(post.user_id, current_user.id, 'like', post_id=post_id)
        current_reaction = reaction_type
    
    return jsonify({
        'success': True,
        'current_reaction': current_reaction,
        'reaction_counts': post.get_reaction_counts(),
        'total_reactions': post.get_total_reactions()
    })


# ============ BOOKMARKS ============

@bp.route('/post/<int:post_id>/bookmark', methods=['POST'])
@login_required
@csrf.exempt
def toggle_bookmark(post_id):
    """Toggle bookmark on a post"""
    post = Post.query.get_or_404(post_id)
    
    existing = Bookmark.query.filter_by(post_id=post_id, user_id=current_user.id).first()
    
    if existing:
        db.session.delete(existing)
        db.session.commit()
        bookmarked = False
    else:
        new_bookmark = Bookmark(post_id=post_id, user_id=current_user.id)
        db.session.add(new_bookmark)
        db.session.commit()
        bookmarked = True
    
    return jsonify({'success': True, 'bookmarked': bookmarked})


# ============ REPORTS ============

@bp.route('/report', methods=['POST'])
@login_required
@csrf.exempt
def submit_report():
    """Submit a report for a post, comment, or user"""
    report_type = request.form.get('report_type')
    target_id = request.form.get('target_id', type=int)
    reason = request.form.get('reason', '')
    description = request.form.get('description', '')
    
    valid_types = ['post', 'comment', 'user']
    valid_reasons = ['spam', 'harassment', 'hate_speech', 'violence', 'misinformation', 'other']
    
    if report_type not in valid_types or not target_id or reason not in valid_reasons:
        return jsonify({'success': False, 'error': 'Invalid report'}), 400
    
    existing = Report.query.filter_by(
        reporter_id=current_user.id, report_type=report_type, target_id=target_id
    ).first()
    
    if existing:
        return jsonify({'success': False, 'error': 'Already reported'}), 400
    
    report = Report(
        reporter_id=current_user.id,
        report_type=report_type,
        target_id=target_id,
        reason=reason,
        description=description
    )
    db.session.add(report)
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Report submitted. We will review it shortly.'})


# ============ COMMENTS ============

@bp.route('/post/<int:post_id>/comment', methods=['POST'])
@login_required
@csrf.exempt
def add_comment_ajax(post_id):
    post = Post.query.get_or_404(post_id)
    content = request.form.get('content', '').strip()
    
    if not content:
        return jsonify({'success': False, 'error': 'Empty comment'}), 400
    
    comment = Comment(content=content, post_id=post_id, user_id=current_user.id, is_approved=True)
    db.session.add(comment)
    db.session.commit()
    
    if post.user_id != current_user.id:
        create_notification(post.user_id, current_user.id, 'comment', post_id=post_id)
    
    return jsonify({
        'success': True,
        'comment': {
            'id': comment.id,
            'content': comment.content,
            'author': current_user.full_name,
            'author_username': current_user.username,
            'author_avatar': current_user.avatar,
            'created_at': comment.created_at.strftime('%b %d at %I:%M %p')
        }
    })

@bp.route('/comment/<int:comment_id>/delete', methods=['POST'])
@login_required
@csrf.exempt
def delete_comment(comment_id):
    comment = Comment.query.get_or_404(comment_id)
    post = Post.query.get_or_404(comment.post_id)

    if comment.user_id != current_user.id and post.user_id != current_user.id and not current_user.is_admin:
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403

    db.session.delete(comment)
    db.session.commit()

    return jsonify({'success': True})

@bp.route('/comment/<int:comment_id>/edit', methods=['POST'])
@login_required
@csrf.exempt
def edit_comment(comment_id):
    comment = Comment.query.get_or_404(comment_id)

    if comment.user_id != current_user.id and not current_user.is_admin:
        return jsonify({'success': False, 'error': 'Unauthorized'}), 403

    content = request.form.get('content', '').strip()

    if not content:
        return jsonify({'success': False, 'error': 'Comment cannot be empty'}), 400

    if len(content) > 1000:
        return jsonify({'success': False, 'error': 'Comment is too long (max 1000 characters)'}), 400

    comment.content = content
    db.session.commit()

    return jsonify({'success': True, 'content': content})

@bp.route('/comment/<int:comment_id>/like', methods=['POST'])
@login_required
@csrf.exempt
def like_comment(comment_id):
    comment = Comment.query.get_or_404(comment_id)

    existing_like = CommentLike.query.filter_by(comment_id=comment_id, user_id=current_user.id).first()

    if existing_like:
        db.session.delete(existing_like)
        db.session.commit()
        liked = False
    else:
        new_like = CommentLike(comment_id=comment_id, user_id=current_user.id)
        db.session.add(new_like)
        db.session.commit()
        liked = True

    return jsonify({'success': True, 'liked': liked, 'like_count': comment.get_like_count()})

@bp.route('/comment/<int:comment_id>/reply', methods=['POST'])
@login_required
@csrf.exempt
def reply_comment(comment_id):
    parent_comment = Comment.query.get_or_404(comment_id)
    content = request.form.get('content', '').strip()

    if not content:
        return jsonify({'success': False, 'error': 'Empty reply'}), 400

    reply = Comment(content=content, post_id=parent_comment.post_id, user_id=current_user.id, parent_comment_id=comment_id, is_approved=True)
    db.session.add(reply)
    db.session.commit()

    if parent_comment.user_id != current_user.id:
        create_notification(parent_comment.user_id, current_user.id, 'reply', post_id=parent_comment.post_id)

    return jsonify({
        'success': True,
        'reply': {
            'id': reply.id,
            'content': reply.content,
            'author': current_user.full_name,
            'author_username': current_user.username,
            'author_avatar': current_user.avatar,
            'created_at': reply.created_at.strftime('%b %d at %I:%M %p')
        }
    })
