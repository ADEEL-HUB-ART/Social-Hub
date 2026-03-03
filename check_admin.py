#!/usr/bin/env python3
from flaskr import create_app, db
from flaskr.models import User

app = create_app()

with app.app_context():
    # Check existing users
    users = User.query.all()
    print("Current users:")
    for user in users:
        print(f"  - {user.username} (Role: {user.role}, Admin: {user.is_admin})")
    
    # Ensure admin user exists
    admin = User.query.filter_by(username='admin').first()
    if not admin:
        print("\nCreating admin user...")
        admin = User(
            username='admin',
            email='admin@example.com',
            first_name='Admin',
            last_name='User',
            role='admin'
        )
        admin.set_password('admin123')
        db.session.add(admin)
        db.session.commit()
        print("Admin user created! Username: admin, Password: admin123")
    else:
        print(f"\nAdmin user exists: {admin.username}")
        print("Make sure you're logged in as admin to see the 'Write Post' option")
