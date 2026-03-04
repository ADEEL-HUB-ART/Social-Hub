from flask import Blueprint, render_template, jsonify, request
from flask_login import login_required, current_user
from flaskr import db
from flaskr.models import Post, PostView, PostLike, Comment, Reaction, SharedPost, User
from sqlalchemy import func, desc
from datetime import datetime, timedelta

bp = Blueprint('analytics', __name__, url_prefix='/analytics')


@bp.route('/dashboard')
@login_required
def dashboard():
    """Personal analytics dashboard for the current user."""
    # Total stats
    total_posts = Post.query.filter_by(user_id=current_user.id, published=True).count()
    total_views = db.session.query(func.sum(Post.views)).filter(Post.user_id == current_user.id).scalar() or 0
    total_likes = PostLike.query.join(Post).filter(Post.user_id == current_user.id).count()
    total_comments = Comment.query.join(Post).filter(Post.user_id == current_user.id).count()
    total_shares = SharedPost.query.join(Post, SharedPost.original_post_id == Post.id).filter(Post.user_id == current_user.id).count()
    total_reactions = Reaction.query.join(Post).filter(Post.user_id == current_user.id).count()

    # Top 10 posts by views
    top_posts = Post.query.filter_by(user_id=current_user.id, published=True)\
        .order_by(Post.views.desc()).limit(10).all()

    # Engagement over last 30 days (likes per day)
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    daily_likes = db.session.query(
        func.date(PostLike.created_at).label('date'),
        func.count(PostLike.id).label('count')
    ).join(Post).filter(
        Post.user_id == current_user.id,
        PostLike.created_at >= thirty_days_ago
    ).group_by(func.date(PostLike.created_at)).all()

    daily_comments = db.session.query(
        func.date(Comment.created_at).label('date'),
        func.count(Comment.id).label('count')
    ).join(Post).filter(
        Post.user_id == current_user.id,
        Comment.created_at >= thirty_days_ago
    ).group_by(func.date(Comment.created_at)).all()

    # Reaction breakdown
    reaction_breakdown = db.session.query(
        Reaction.reaction_type,
        func.count(Reaction.id)
    ).join(Post).filter(
        Post.user_id == current_user.id
    ).group_by(Reaction.reaction_type).all()

    # Convert Row objects to serializable dicts
    daily_likes_data = [{'date': str(row.date), 'count': row.count} for row in daily_likes]
    daily_comments_data = [{'date': str(row.date), 'count': row.count} for row in daily_comments]
    reaction_breakdown_data = [{'type': row[0], 'count': row[1]} for row in reaction_breakdown]

    # Follower count
    follower_count = current_user.get_follower_count()
    following_count = current_user.get_following_count()

    return render_template('analytics/dashboard.html',
        total_posts=total_posts,
        total_views=total_views,
        total_likes=total_likes,
        total_comments=total_comments,
        total_shares=total_shares,
        total_reactions=total_reactions,
        top_posts=top_posts,
        daily_likes=daily_likes_data,
        daily_comments=daily_comments_data,
        reaction_breakdown=reaction_breakdown_data,
        follower_count=follower_count,
        following_count=following_count
    )


@bp.route('/post/<int:post_id>')
@login_required
def post_detail(post_id):
    """Detailed analytics for a single post."""
    post = Post.query.get_or_404(post_id)
    if post.user_id != current_user.id and not current_user.is_admin:
        return jsonify({'error': 'Access denied'}), 403

    # View history over last 30 days
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    daily_views = db.session.query(
        func.date(PostView.created_at).label('date'),
        func.count(PostView.id).label('count')
    ).filter(
        PostView.post_id == post_id,
        PostView.created_at >= thirty_days_ago
    ).group_by(func.date(PostView.created_at)).all()

    # Like timeline
    daily_likes = db.session.query(
        func.date(PostLike.created_at).label('date'),
        func.count(PostLike.id).label('count')
    ).filter(
        PostLike.post_id == post_id,
        PostLike.created_at >= thirty_days_ago
    ).group_by(func.date(PostLike.created_at)).all()

    # Reaction breakdown for this post
    reactions = post.get_reaction_counts()

    return render_template('analytics/post_detail.html',
        post=post,
        daily_views=daily_views,
        daily_likes=daily_likes,
        reactions=reactions
    )
