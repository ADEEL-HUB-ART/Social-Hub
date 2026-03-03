from flask import Blueprint, render_template, request, jsonify
from flaskr.models import Post, Category, Tag

bp = Blueprint('search', __name__)

@bp.route('/search')
def search():
    """Full-text search for posts"""
    query = request.args.get('q', '').strip()
    category_id = request.args.get('category', type=int)
    page = request.args.get('page', 1, type=int)

    posts_query = Post.query.filter_by(published=True)

    if query:
        # Search in post title, content, excerpt, category name, and tags
        posts_query = posts_query.outerjoin(Category).outerjoin(Post.tags).filter(
            Post.title.ilike(f'%{query}%') |
            Post.content.ilike(f'%{query}%') |
            Post.excerpt.ilike(f'%{query}%') |
            Category.name.ilike(f'%{query}%') |
            Tag.name.ilike(f'%{query}%')
        )

    if category_id:
        posts_query = posts_query.filter(Post.category_id == category_id)

    posts = posts_query.order_by(Post.created_at.desc()).paginate(
        page=page, per_page=6, error_out=False
    )

    categories = Category.query.all()

    return render_template('blog/search.html',
                         posts=posts,
                         query=query,
                         category_id=category_id,
                         categories=categories)

@bp.route('/api/search/suggestions')
def search_suggestions():
    """Return search suggestions for autocomplete"""
    query = request.args.get('q', '').strip()

    if len(query) < 2:
        return jsonify([])

    suggestions = Post.query.filter(
        Post.title.ilike(f'{query}%'),
        Post.published == True
    ).with_entities(Post.title).limit(10).all()

    return jsonify([s[0] for s in suggestions])

@bp.route('/tag/<tag_slug>')
def tag(tag_slug):
    """Display all posts with a specific tag"""
    page = request.args.get('page', 1, type=int)
    tag = Tag.query.filter_by(slug=tag_slug).first_or_404()

    posts = tag.posts.filter_by(published=True)\
        .order_by(Post.created_at.desc())\
        .paginate(page=page, per_page=6, error_out=False)

    return render_template('blog/tag.html', tag=tag, posts=posts)

@bp.route('/tags')
def all_tags():
    """Display all tags (tag cloud)"""
    tags = Tag.query.all()
    return render_template('blog/tags.html', tags=tags)

