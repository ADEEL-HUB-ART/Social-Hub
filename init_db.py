#!/usr/bin/env python3
"""
Professional Blog Application Setup Script
"""

import os
from flaskr import create_app, db
from flaskr.models import User, Post, Category

def init_database():
    """Initialize the database with sample data"""
    app = create_app()
    
    with app.app_context():
        # Create all tables
        db.create_all()
        
        # Create sample categories
        categories = [
            Category(name='Technology', description='Latest tech trends and insights'),
            Category(name='Lifestyle', description='Life tips and personal experiences'),
            Category(name='Business', description='Business strategies and entrepreneurship'),
            Category(name='Travel', description='Travel guides and experiences'),
        ]
        
        for category in categories:
            if not Category.query.filter_by(name=category.name).first():
                db.session.add(category)
        
        # Create admin user
        admin = User.query.filter_by(username='admin').first()
        if not admin:
            admin = User(
                username='admin',
                email='admin@example.com',
                first_name='Admin',
                last_name='User',
                role='admin'  # Set as admin
            )
            admin.set_password('admin123')
            db.session.add(admin)
        
        # Create sample posts
        sample_posts = [
            {
                'title': 'Welcome to Professional Blog',
                'content': '''Welcome to our professional blogging platform! This is where amazing stories come to life.
                
                Our platform offers a modern, clean interface for both writers and readers. Whether you're sharing your expertise, telling your story, or exploring new ideas, you'll find everything you need here.
                
                Features include:
                - Rich text editing
                - Image uploads
                - Category organization
                - User profiles
                - Responsive design
                
                Start your blogging journey today!''',
                'excerpt': 'Welcome to our professional blogging platform where amazing stories come to life.',
                'published': True,
                'category_id': 1
            },
            {
                'title': 'The Future of Web Development',
                'content': '''Web development is evolving rapidly with new technologies and frameworks emerging constantly.
                
                In this post, we explore the latest trends including:
                - Progressive Web Apps (PWAs)
                - Serverless architecture
                - AI integration
                - Modern CSS frameworks
                
                The future looks bright for web developers who stay current with these trends.''',
                'excerpt': 'Exploring the latest trends in web development and what the future holds.',
                'published': True,
                'category_id': 1
            }
        ]
        
        for post_data in sample_posts:
            if not Post.query.filter_by(title=post_data['title']).first():
                post = Post(
                    title=post_data['title'],
                    content=post_data['content'],
                    excerpt=post_data['excerpt'],
                    published=post_data['published'],
                    author=admin,
                    category_id=post_data['category_id']
                )
                db.session.add(post)
        
        db.session.commit()
        print("Database initialized successfully!")
        print("Admin user created: username='admin', password='admin123'")

if __name__ == '__main__':
    init_database()
