# SocialHub / Professional Flask Blog

A feature-rich, production-ready full-stack Social Network and Blogging platform built with Python and Flask. Designed with a modern, responsive user interface, it supports comprehensive user interactions including real-time posts, direct messaging, friend requests, notifications, and an administrative dashboard.

## 🚀 Features Overview

### User & Social Engagement
- **User Authentication**: Secure Registration, Login, and Auth Flows utilizing Werkzeug cryptography. Supports OTP and Email password resets.
- **Dynamic Profiles**: Avatar uploads, custom banners, bio management, and personal post timelines.
- **Connecting with Others**: Fully-fleshed Friend Request system (Add, Accept, Decline, Remove) with mutual friend tracking.
- **Direct Messaging**: 1-on-1 private messaging and chat histories between users.
- **Real-time Notifications**: On-site alerts for friend requests, post comments, new messages, and administrative actions.

### Content Management & Publishing
- **Smart Feed**: Chronological feeds, personalized content filtering, and robust site-wide search for users and posts.
- **Rich Media Posts**: Text posts, image galleries, and structured markdown articles. Supports image cropping and optimized loading.
- **Interactive Comments & Likes**: Multi-tier replies, persistent comments, and real-time like counters.

### Complete Administration
- **Admin Dashboard**: System metrics, deep user management, content moderation guidelines, and role-based access control (Admin, Moderator, Standard User).

### Professional UI/UX
- **Modern Design**: Built on Bootstrap 5 but heavily customized to mirror contemporary social platforms (e.g. Facebook/Instagram aesthetics).
- **Responsive Layout**: Pixel-perfect view scaling bridging Desktop, Tablet, and Mobile devices perfectly seamlessly.

---

## 🛠 Project Structure

An overview of our professional project setup emphasizing clarity and separation of concerns:

```text
FlaskProject/
├── flaskr/                   # Main Application Package
│   ├── static/               # CSS, JS, and Image asset directories
│   ├── templates/            # HTML Templates (Jinja2) using a consistent base
│   ├── __init__.py           # App factory setup (Flask App Initialization)
│   ├── admin.py              # Admin dashboard and user privilege management
│   ├── auth.py               # User authentication routes and password control
│   ├── blog.py               # Blog/Post creation and timeline interactions
│   ├── comments.py           # Comment management on posts
│   ├── email_utils.py        # Email sending utilities routines
│   ├── errors.py             # Custom application error handlers (e.g. 404, 500)
│   ├── forms.py              # Form validation models (WTForms framework)
│   ├── main.py               # Main landing pages route
│   ├── messages.py           # Direct messaging and chat route system
│   ├── models.py             # Database schemas via SQLAlchemy (Users, Posts, DB queries)
│   ├── notifications.py      # Real-time event notification management
│   └── search.py             # Internal application search capability
├── migrations/               # Alembic database migration files tracking schema history
├── instance/                 # Instance-specific configuration (e.g. SQLite database context)
├── tests/                    # Unit & System Testing
├── .env.example              # Example file to track environment variables
├── app.py                    # Root entry point initializing the service
├── config.py                 # Core application configuration classes
├── init_db.py / fix*.py      # DB scripting modules for debugging and structure fixes
├── docker-compose.yml        # Docker configuration file for containerized instances
└── requirements.txt          # Verified standard Python dependencies
```

---

## 💻 How to Run the Project Local Server

**1. Clone the Repository & Configure the Environment**
```bash
# Enter the root of your newly cloned repository
cd FlaskProject

# Set up your Python Virtual Environment to keep dependencies clean
python -m venv .venv

# Activate the virtual environment
# On Linux/macOS:
source .venv/bin/activate
# On Windows:
.venv\Scripts\activate

# Install the necessary pip packages
pip install -r requirements.txt
```

**2. Configure Environment Variables**
Copy the placeholder `.env.example` into a local `.env` and adjust the variables to hook up databases appropriately.
```bash
cp .env.example .env
```
*(Open `.env` and fill in secrets like `SECRET_KEY`, `DATABASE_URL`, `MAIL_SERVER`...)*

**3. Database Initialization & Startup**
For fresh installs, set up the SQLite (or Postgres) database matching your `.env` parameters:
```bash
python init_db.py
```
*(Optionally you can run standard alembic `flask db upgrade` if using Flask-Migrate instead)*

**4. Run the Flash Development Server**
Start up the web app:
```bash
python app.py
# or fallback to:
# flask --app app.py run
```
Access the application at `http://localhost:5000` (or `http://127.0.0.1:5000`).

Default Admin login if initial seeded data exists:
- **Username**: `admin`
- **Password**: `admin123`

---

## 🐳 Docker Deployment

You can fully run this stack using the pre-configured `docker-compose` settings.
```bash
docker-compose up --build
```

---

## License
Provided for open source usage under standard MIT licensing clauses.
