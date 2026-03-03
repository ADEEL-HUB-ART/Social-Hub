from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, abort
from flask_login import login_required, current_user
from flaskr import db
from flaskr.models import Comment, Post, CommentLike
from flaskr.notifications import create_notification

bp = Blueprint('comments', __name__)

@bp.route('/post/<int:post_id>/comment', methods=['POST'])
@login_required
def add_comment(post_id):
    """Add a new comment to a post"""
    post = Post.query.get_or_404(post_id)

    content = request.form.get('content', '').strip()
    parent_comment_id = request.form.get('parent_comment_id', type=int)

    if not content:
        flash('Comment cannot be empty!', 'danger')
        return redirect(url_for('blog.post', id=post_id))

    if len(content) > 1000:
        flash('Comment is too long (max 1000 characters)!', 'danger')
        return redirect(url_for('blog.post', id=post_id))

    comment = Comment(
        content=content,
        author=current_user,
        post=post,
        parent_comment_id=parent_comment_id if parent_comment_id else None,
        is_approved=True  # Auto-approve for now, can be changed for moderation
    )

    db.session.add(comment)
    db.session.commit()
    
    # Create notification for post author
    create_notification(post.user_id, current_user.id, 'comment', post_id=post_id, comment_id=comment.id)

    flash('Comment posted successfully!', 'success')
    return redirect(url_for('blog.post', id=post_id))

@bp.route('/comment/<int:comment_id>/edit', methods=['POST'])
@login_required
def edit_comment(comment_id):
    """Edit a comment"""
    comment = Comment.query.get_or_404(comment_id)

    # Check permission
    if comment.author != current_user and not current_user.is_admin:
        abort(403)

    content = request.form.get('content', '').strip()

    if not content:
        flash('Comment cannot be empty!', 'danger')
    elif len(content) > 1000:
        flash('Comment is too long (max 1000 characters)!', 'danger')
    else:
        comment.content = content
        db.session.commit()
        flash('Comment updated successfully!', 'success')

    return redirect(url_for('blog.post', id=comment.post_id))

@bp.route('/comment/<int:comment_id>/delete', methods=['POST'])
@login_required
def delete_comment(comment_id):
    """Delete a comment"""
    comment = Comment.query.get_or_404(comment_id)
    post_id = comment.post_id

    # Check permission
    if comment.author != current_user and not current_user.is_admin:
        return jsonify({'success': False, 'error': 'Permission denied'}), 403

    db.session.delete(comment)
    db.session.commit()

    return jsonify({'success': True})

@bp.route('/comment/<int:comment_id>/reply', methods=['POST'])
@login_required
def reply_comment(comment_id):
    """Reply to a comment"""
    parent_comment = Comment.query.get_or_404(comment_id)
    content = request.form.get('content', '').strip()

    if not content:
        return jsonify({'success': False, 'error': 'Reply cannot be empty'}), 400

    reply = Comment(
        content=content,
        author=current_user,
        post_id=parent_comment.post_id,
        parent_comment_id=comment_id,
        is_approved=True
    )
    db.session.add(reply)
    db.session.commit()

    return jsonify({'success': True})

@bp.route('/comment/<int:comment_id>/like', methods=['POST'])
@login_required
def like_comment(comment_id):
    """Like/Unlike a comment (AJAX)"""
    comment = Comment.query.get_or_404(comment_id)

    existing_like = CommentLike.query.filter_by(
        user_id=current_user.id,
        comment_id=comment_id
    ).first()

    if existing_like:
        db.session.delete(existing_like)
        db.session.commit()
        return jsonify({'success': True, 'liked': False, 'like_count': comment.get_like_count()})
    else:
        like = CommentLike(user_id=current_user.id, comment_id=comment_id)
        db.session.add(like)
        db.session.commit()
        return jsonify({'success': True, 'liked': True, 'like_count': comment.get_like_count()})

@bp.route('/comment/<int:comment_id>/approve', methods=['POST'])
@login_required
def approve_comment(comment_id):
    """Approve a pending comment (Admin only)"""
    if not current_user.is_admin:
        abort(403)

    comment = Comment.query.get_or_404(comment_id)
    comment.is_approved = True
    db.session.commit()

    return redirect(request.referrer or url_for('blog.post', id=comment.post_id))

