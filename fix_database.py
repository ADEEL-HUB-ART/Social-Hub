#!/usr/bin/env python
"""
Database Fix Script - Resolves permission and initialization issues
"""

import os
import sys
import stat

sys.path.insert(0, os.path.dirname(__file__))

from flaskr import create_app, db

def fix_database_permissions():
    """Fix database file permissions"""
    db_path = 'instance/blog.db'

    if os.path.exists(db_path):
        # Make file readable and writable
        os.chmod(db_path, stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP | stat.S_IWGRP | stat.S_IROTH)
        print(f"✅ Fixed permissions for {db_path}")

    # Make directory writable
    os.chmod('instance', stat.S_IRWXU | stat.S_IRWXG | stat.S_IROTH | stat.S_IXOTH)
    print("✅ Fixed permissions for instance/ directory")

def reinitialize_database():
    """Reinitialize database"""
    app = create_app()

    with app.app_context():
        print("\n🔄 Reinitializing database...")
        db.create_all()
        print("✅ Database tables created")

        # Import models after creating tables
        from flaskr.models import User, Category, Tag

        # Create default categories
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
            print(f"✅ Created {len(categories)} categories")

        # Create default tags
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
            print(f"✅ Created {len(tags)} tags")

        # Create admin user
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

        print("\n" + "="*50)
        print("✅ DATABASE FIXED AND READY!")
        print("="*50)
        print("\nStats:")
        print(f"   Users: {User.query.count()}")
        print(f"   Categories: {Category.query.count()}")
        print(f"   Tags: {Tag.query.count()}")
        print("\n✨ Application is ready to use!")
        print("🚀 Start with: python app.py")

if __name__ == '__main__':
    try:
        fix_database_permissions()
        reinitialize_database()
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

