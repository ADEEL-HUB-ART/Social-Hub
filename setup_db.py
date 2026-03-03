#!/usr/bin/env python
"""
Database setup script for Flask Blog Pro
This script initializes the database with all pro-level features
"""

import os
import sys
from datetime import datetime

# Add project to path
sys.path.insert(0, os.path.dirname(__file__))

from flaskr import create_app, db
from flaskr.models import User, Post, Comment, Category, Tag

def init_database():
    """Initialize database with tables"""
    app = create_app()

    with app.app_context():
        print("🔄 Creating database tables...")
        db.create_all()
        print("✅ Database tables created successfully!")

        # Create default categories if they don't exist
        if Category.query.count() == 0:
            print("\n📁 Creating default categories...")
            categories = [
                Category(name="Technology", slug="technology", description="Tech articles and tutorials"),
                Category(name="Lifestyle", slug="lifestyle", description="Lifestyle and personal growth"),
                Category(name="Business", slug="business", description="Business and entrepreneurship"),
                Category(name="Travel", slug="travel", description="Travel and adventures"),
            ]
            for cat in categories:
                db.session.add(cat)
            db.session.commit()
            print(f"✅ Created {len(categories)} default categories!")

        # Create default tags if they don't exist
        if Tag.query.count() == 0:
            print("\n🏷️ Creating default tags...")
            tags = [
                Tag(name="Python", slug="python"),
                Tag(name="Flask", slug="flask"),
                Tag(name="Web Development", slug="web-development"),
                Tag(name="Tips", slug="tips"),
                Tag(name="Tutorial", slug="tutorial"),
                Tag(name="News", slug="news"),
            ]
            for tag in tags:
                db.session.add(tag)
            db.session.commit()
            print(f"✅ Created {len(tags)} default tags!")

        # Create admin user if it doesn't exist
        if User.query.filter_by(username='admin').first() is None:
            print("\n👤 Creating admin user...")
            admin = User(
                username='admin',
                email='admin@example.com',
                first_name='Admin',
                last_name='User',
                role='admin',
                bio='I am the administrator of this blog.',
                newsletter_enabled=True
            )
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            print("✅ Admin user created!")
            print("   Username: admin")
            print("   Password: admin123")

        print("\n" + "="*50)
        print("🎉 Database initialization complete!")
        print("="*50)
        print("\n📊 Database Statistics:")
        print(f"   Users: {User.query.count()}")
        print(f"   Posts: {Post.query.count()}")
        print(f"   Comments: {Comment.query.count()}")
        print(f"   Categories: {Category.query.count()}")
        print(f"   Tags: {Tag.query.count()}")
        print("\n✨ Your Flask Blog Pro is ready to go!")
        print("\n🚀 Start the server with: python app.py")

if __name__ == '__main__':
    try:
        init_database()
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)

