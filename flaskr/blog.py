import os
from flask import Blueprint, render_template, redirect, url_for, flash, request, abort, session, jsonify
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from datetime import datetime

from flaskr import db, csrf
from flaskr.models import Post, Category, Tag, Comment, PostLike, PostView, CommentLike, Reaction, Bookmark, Report, SharedPost, PostImage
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
    
    # Track view
    if current_user.is_authenticated:
        existing = PostView.query.filter_by(post_id=id, user_id=current_user.id).first()
        if not existing:
            view = PostView(post_id=id, user_id=current_user.id, ip_address=request.remote_addr)
            db.session.add(view)
            post.views += 1
            db.session.commit()
    else:
        ip = request.remote_addr
        existing = PostView.query.filter_by(post_id=id, ip_address=ip, user_id=None).first()
        if not existing:
            view = PostView(post_id=id, ip_address=ip)
            db.session.add(view)
            post.views += 1
            db.session.commit()

    comments = Comment.query.filter_by(post_id=id, parent_comment_id=None, is_approved=True)\
        .order_by(Comment.created_at.desc()).all()
    form = CommentForm()
    categories = Category.query.all()
    
    return render_template('blog/post.html', post=post, comments=comments, form=form, categories=categories)

@bp.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    if not current_user.is_editor:
        abort(403)
    
    form = PostForm()
    categories = Category.query.all()
    tags = Tag.query.all()
    form.category.choices = [(0, 'Select Category')] + [(c.id, c.name) for c in categories]
    form.tags.choices = [(t.id, t.name) for t in tags]
    
    if form.validate_on_submit():
        from slugify import slugify as _slugify  # python-slugify
        
        title = form.title.data or 'Untitled Post'
        slug = _slugify(title) or f'post-{int(datetime.utcnow().timestamp())}'
        
        # Ensure unique slug
        existing = Post.query.filter_by(slug=slug).first()
        if existing:
            slug = f"{slug}-{int(datetime.utcnow().timestamp())}"
        
        post = Post(
            title=title,
            slug=slug,
            content=form.content.data,
            excerpt=form.excerpt.data or form.content.data[:200],
            user_id=current_user.id,
            published=form.published.data,
            published_at=datetime.utcnow() if form.published.data else None
        )
        
        if form.category.data and form.category.data != 0:
            post.category_id = form.category.data
        
        if form.tags.data:
            selected_tags = Tag.query.filter(Tag.id.in_(form.tags.data)).all()
            post.tags = selected_tags
        
        # Handle featured image
        if form.featured_image.data:
            file = form.featured_image.data
            filename = secure_filename(f"{int(datetime.utcnow().timestamp())}_{file.filename}")
            from flask import current_app
            filepath = os.path.join(current_app.root_path, 'static', 'uploads', filename)
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            file.save(filepath)
            post.featured_image = filename
        
        # Handle featured video
        if form.featured_video.data:
            file = form.featured_video.data
            filename = secure_filename(f"vid_{int(datetime.utcnow().timestamp())}_{file.filename}")
            from flask import current_app
            filepath = os.path.join(current_app.root_path, 'static', 'uploads', filename)
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            file.save(filepath)
            post.featured_video = filename
        
        post.calculate_reading_time()
        db.session.add(post)
        db.session.commit()
        
        # Handle gallery images (multi-image upload)
        gallery_files = request.files.getlist('gallery_images')
        for idx, gfile in enumerate(gallery_files):
            if gfile and gfile.filename:
                gfilename = secure_filename(f"gallery_{post.id}_{idx}_{gfile.filename}")
                from flask import current_app
                gpath = os.path.join(current_app.root_path, 'static', 'uploads', gfilename)
                os.makedirs(os.path.dirname(gpath), exist_ok=True)
                gfile.save(gpath)
                img = PostImage(post_id=post.id, image_path=gfilename, order=idx)
                db.session.add(img)
        
        db.session.commit()
        
        # Process mentions
        from flaskr.mentions import notify_mentioned_users
        notify_mentioned_users(post.content, current_user, post_id=post.id)
        
        flash('Post created successfully!', 'success')
        return redirect(url_for('blog.post', id=post.id))
    
    return render_template('blog/create.html', form=form, categories=categories, tags=tags)

@bp.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit(id):
    post = Post.query.get_or_404(id)
    if post.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    
    form = PostForm(obj=post)
    categories = Category.query.all()
    tags = Tag.query.all()
    form.category.choices = [(0, 'Select Category')] + [(c.id, c.name) for c in categories]
    form.tags.choices = [(t.id, t.name) for t in tags]
    
    if form.validate_on_submit():
        post.title = form.title.data or post.title
        post.content = form.content.data
        post.excerpt = form.excerpt.data or form.content.data[:200]
        
        if form.category.data and form.category.data != 0:
            post.category_id = form.category.data
        
        if form.tags.data:
            selected_tags = Tag.query.filter(Tag.id.in_(form.tags.data)).all()
            post.tags = selected_tags
        
        was_draft = not post.published
        post.published = form.published.data
        if was_draft and post.published:
            post.published_at = datetime.utcnow()
        
        if form.featured_image.data:
            file = form.featured_image.data
            filename = secure_filename(f"{int(datetime.utcnow().timestamp())}_{file.filename}")
            from flask import current_app
            filepath = os.path.join(current_app.root_path, 'static', 'uploads', filename)
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            file.save(filepath)
            post.featured_image = filename
        
        if form.featured_video.data:
            file = form.featured_video.data
            filename = secure_filename(f"vid_{int(datetime.utcnow().timestamp())}_{file.filename}")
            from flask import current_app
            filepath = os.path.join(current_app.root_path, 'static', 'uploads', filename)
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            file.save(filepath)
            post.featured_video = filename
        
        # Handle gallery images
        gallery_files = request.files.getlist('gallery_images')
        existing_count = len(post.images) if post.images else 0
        for idx, gfile in enumerate(gallery_files):
            if gfile and gfile.filename:
                gfilename = secure_filename(f"gallery_{post.id}_{existing_count + idx}_{gfile.filename}")
                from flask import current_app
                gpath = os.path.join(current_app.root_path, 'static', 'uploads', gfilename)
                os.makedirs(os.path.dirname(gpath), exist_ok=True)
                gfile.save(gpath)
                img = PostImage(post_id=post.id, image_path=gfilename, order=existing_count + idx)
                db.session.add(img)
        
        post.calculate_reading_time()
        db.session.commit()
        
        # Process mentions
        from flaskr.mentions import notify_mentioned_users
        notify_mentioned_users(post.content, current_user, post_id=post.id)
        
        flash('Post updated successfully!', 'success')
        return redirect(url_for('blog.post', id=post.id))
    
    if request.method == 'GET':
        form.category.data = post.category_id or 0
        form.tags.data = [t.id for t in post.tags]
        form.published.data = post.published
    
    return render_template('blog/edit.html', form=form, post=post, categories=categories, tags=tags)

@bp.route('/delete/<int:id>', methods=['POST'])
@login_required
def delete(id):
    post = Post.query.get_or_404(id)
    if post.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    db.session.delete(post)
    db.session.commit()
    flash('Post deleted.', 'info')
    return redirect(url_for('main.index'))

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

@bp.route('/like/<int:post_id>', methods=['POST'])
@login_required
def like_post(post_id):
    post = Post.query.get_or_404(post_id)
    existing = PostLike.query.filter_by(user_id=current_user.id, post_id=post_id).first()
    
    if existing:
        db.session.delete(existing)
        db.session.commit()
        return jsonify({'success': True, 'liked': False, 'count': post.get_like_count()})
    
    like = PostLike(user_id=current_user.id, post_id=post_id)
    db.session.add(like)
    db.session.commit()
    
    create_notification(post.user_id, current_user.id, 'like', post_id=post_id)
    return jsonify({'success': True, 'liked': True, 'count': post.get_like_count()})


# ============ REACTIONS ============

@bp.route('/react/<int:post_id>', methods=['POST'])
@login_required
def react_post(post_id):
    """Add, change, or remove an emoji reaction on a post"""
    post = Post.query.get_or_404(post_id)
    reaction_type = request.form.get('reaction_type', 'like')
    
    existing = Reaction.query.filter_by(user_id=current_user.id, post_id=post_id).first()
    
    if existing:
        if existing.reaction_type == reaction_type:
            db.session.delete(existing)
            db.session.commit()
            return jsonify({
                'success': True, 'removed': True,
                'counts': post.get_reaction_counts(), 'total': post.get_total_reactions()
            })
        else:
            existing.reaction_type = reaction_type
            db.session.commit()
            return jsonify({
                'success': True, 'changed': True,
                'counts': post.get_reaction_counts(), 'total': post.get_total_reactions()
            })
    
    reaction = Reaction(user_id=current_user.id, post_id=post_id, reaction_type=reaction_type)
    db.session.add(reaction)
    db.session.commit()
    
    create_notification(post.user_id, current_user.id, 'like', post_id=post_id)
    return jsonify({
        'success': True, 'added': True,
        'counts': post.get_reaction_counts(), 'total': post.get_total_reactions()
    })


# ============ BOOKMARKS ============

@bp.route('/bookmark/<int:post_id>', methods=['POST'])
@login_required
def toggle_bookmark(post_id):
    """Toggle bookmark on a post"""
    post = Post.query.get_or_404(post_id)
    existing = Bookmark.query.filter_by(user_id=current_user.id, post_id=post_id).first()
    
    if existing:
        db.session.delete(existing)
        db.session.commit()
        return jsonify({'success': True, 'bookmarked': False})
    
    bookmark = Bookmark(user_id=current_user.id, post_id=post_id)
    db.session.add(bookmark)
    db.session.commit()
    return jsonify({'success': True, 'bookmarked': True})


# ============ SHARING / REPOST ============

@bp.route('/share/<int:post_id>', methods=['POST'])
@login_required
def share_post(post_id):
    """Share/repost a post to your timeline."""
    post = Post.query.get_or_404(post_id)
    comment = request.form.get('comment', '').strip()
    
    # Check if already shared
    existing = SharedPost.query.filter_by(user_id=current_user.id, original_post_id=post_id).first()
    if existing:
        db.session.delete(existing)
        db.session.commit()
        return jsonify({'success': True, 'shared': False, 'count': post.get_share_count()})
    
    share = SharedPost(user_id=current_user.id, original_post_id=post_id, comment=comment)
    db.session.add(share)
    db.session.commit()
    
    create_notification(post.user_id, current_user.id, 'share', post_id=post_id)
    return jsonify({'success': True, 'shared': True, 'count': post.get_share_count()})


# ============ REPORTS ============

@bp.route('/report', methods=['POST'])
@login_required
def submit_report():
    """Submit a report for a post, comment, or user"""
    report_type = request.form.get('report_type')
    target_id = request.form.get('target_id', type=int)
    reason = request.form.get('reason')
    description = request.form.get('description', '')
    
    if not all([report_type, target_id, reason]):
        return jsonify({'success': False, 'error': 'Missing fields'}), 400
    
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
    
    return jsonify({'success': True, 'message': 'Report submitted successfully'})


# ============ COMMENTS ============

@bp.route('/comment/<int:post_id>/add', methods=['POST'])
@login_required
def add_comment_ajax(post_id):
    post = Post.query.get_or_404(post_id)
    content = request.form.get('content', '').strip()
    
    if not content:
        return jsonify({'success': False, 'error': 'Comment cannot be empty'}), 400
    
    comment = Comment(
        content=content,
        user_id=current_user.id,
        post_id=post_id,
        is_approved=True
    )
    db.session.add(comment)
    db.session.commit()
    
    create_notification(post.user_id, current_user.id, 'comment', post_id=post_id, comment_id=comment.id)
    
    # Process mentions in comments
    from flaskr.mentions import notify_mentioned_users
    notify_mentioned_users(content, current_user, post_id=post_id, comment_id=comment.id)
    
    return jsonify({
        'success': True,
        'comment': {
            'id': comment.id,
            'content': comment.content,
            'author': current_user.full_name,
            'author_avatar': current_user.avatar,
            'created_at': comment.created_at.isoformat()
        }
    })

@bp.route('/comment/<int:comment_id>/delete', methods=['POST'])
@login_required
def delete_comment(comment_id):
    comment = Comment.query.get_or_404(comment_id)
    if comment.user_id != current_user.id and not current_user.is_admin:
        return jsonify({'success': False, 'error': 'Permission denied'}), 403
    
    db.session.delete(comment)
    db.session.commit()
    return jsonify({'success': True})

@bp.route('/comment/<int:comment_id>/edit', methods=['POST'])
@login_required
def edit_comment(comment_id):
    comment = Comment.query.get_or_404(comment_id)
    if comment.user_id != current_user.id and not current_user.is_admin:
        return jsonify({'success': False, 'error': 'Permission denied'}), 403
    
    content = request.form.get('content', '').strip()
    if not content:
        return jsonify({'success': False, 'error': 'Comment cannot be empty'}), 400
    
    comment.content = content
    db.session.commit()
    
    return jsonify({'success': True, 'content': content})

@bp.route('/comment/<int:comment_id>/like', methods=['POST'])
@login_required
def like_comment(comment_id):
    comment = Comment.query.get_or_404(comment_id)
    existing = CommentLike.query.filter_by(user_id=current_user.id, comment_id=comment_id).first()
    
    if existing:
        db.session.delete(existing)
        db.session.commit()
        return jsonify({'success': True, 'liked': False, 'like_count': comment.get_like_count()})
    
    like = CommentLike(user_id=current_user.id, comment_id=comment_id)
    db.session.add(like)
    db.session.commit()
    return jsonify({'success': True, 'liked': True, 'like_count': comment.get_like_count()})

@bp.route('/comment/<int:comment_id>/reply', methods=['POST'])
@login_required
def reply_comment(comment_id):
    parent = Comment.query.get_or_404(comment_id)
    content = request.form.get('content', '').strip()
    
    if not content:
        return jsonify({'success': False, 'error': 'Reply cannot be empty'}), 400
    
    reply = Comment(
        content=content,
        user_id=current_user.id,
        post_id=parent.post_id,
        parent_comment_id=comment_id,
        is_approved=True
    )
    db.session.add(reply)
    db.session.commit()
    
    create_notification(parent.user_id, current_user.id, 'comment', post_id=parent.post_id, comment_id=reply.id)
    
    # Process mentions in replies
    from flaskr.mentions import notify_mentioned_users
    notify_mentioned_users(content, current_user, post_id=parent.post_id, comment_id=reply.id)
    
    return jsonify({
        'success': True,
        'reply': {
            'id': reply.id,
            'content': reply.content,
            'author': current_user.full_name,
            'author_avatar': current_user.avatar,
            'created_at': reply.created_at.isoformat()
        }
    })


# ============ GALLERY IMAGE DELETION ============

@bp.route('/image/<int:image_id>/delete', methods=['POST'])
@login_required
def delete_gallery_image(image_id):
    """Delete a gallery image from a post."""
    image = PostImage.query.get_or_404(image_id)
    post = Post.query.get_or_404(image.post_id)
    
    if post.user_id != current_user.id and not current_user.is_admin:
        return jsonify({'success': False, 'error': 'Permission denied'}), 403
    
    # Delete file from disk
    from flask import current_app
    filepath = os.path.join(current_app.root_path, 'static', 'uploads', image.image_path)
    if os.path.exists(filepath):
        os.remove(filepath)
    
    db.session.delete(image)
    db.session.commit()
    
    return jsonify({'success': True})
