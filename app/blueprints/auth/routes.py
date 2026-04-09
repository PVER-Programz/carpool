"""Auth blueprint routes."""
import os
from flask import (
    render_template, redirect, url_for, session,
    request, flash, current_app, jsonify
)
from flask_login import login_user, logout_user, login_required, current_user
from authlib.integrations.flask_client import OAuth

from . import auth_bp
from ...extensions import db
from ...models.user import User

oauth = OAuth()
google = None


def init_oauth(app):
    oauth.init_app(app)
    global google
    google = oauth.register(
        name="google",
        client_id=app.config.get("GOOGLE_CLIENT_ID"),
        client_secret=app.config.get("GOOGLE_CLIENT_SECRET"),
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={"scope": "openid email profile"},
    )


@auth_bp.route("/login")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("rides.index"))
    demo_users = []
    if current_app.config.get("DEV_MODE"):
        demo_users = User.query.filter_by(is_active=True).limit(8).all()
    return render_template("auth/login.html", demo_users=demo_users)


@auth_bp.route("/google")
def google_login():
    if current_app.config.get("DEV_MODE") and not current_app.config.get("GOOGLE_CLIENT_ID"):
        flash("Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to enable real Google login.", "warning")
        return redirect(url_for("auth.login"))
    callback_url = url_for("auth.google_callback", _external=True)
    return google.authorize_redirect(callback_url)


@auth_bp.route("/google/callback")
def google_callback():
    try:
        token = google.authorize_access_token()
        user_info = token.get("userinfo") or google.userinfo()
    except Exception as e:
        flash(f"Google login failed: {e}", "danger")
        return redirect(url_for("auth.login"))

    google_id = user_info.get("sub")
    email = user_info.get("email")
    name = user_info.get("name", email)
    picture = user_info.get("picture", "")

    user = User.query.filter_by(google_id=google_id).first()
    if not user:
        user = User.query.filter_by(email=email).first()
        if user:
            user.google_id = google_id
            user.profile_pic = picture
        else:
            user = User(
                google_id=google_id,
                email=email,
                name=name,
                profile_pic=picture,
            )
            db.session.add(user)
    db.session.commit()
    login_user(user, remember=True)
    flash(f"Welcome, {user.name}!", "success")
    next_page = request.args.get("next") or url_for("rides.index")
    return redirect(next_page)


@auth_bp.route("/dev-login/<int:user_id>")
def dev_login(user_id):
    """DEV MODE ONLY: instantly log in as any user."""
    if not current_app.config.get("DEV_MODE"):
        flash("Dev login is disabled in production.", "danger")
        return redirect(url_for("auth.login"))
    user = User.query.get(user_id)
    if not user:
        flash("User not found.", "danger")
        return redirect(url_for("auth.login"))
    login_user(user, remember=True)
    flash(f"Logged in as {user.name} (dev mode).", "info")
    return redirect(url_for("rides.index"))


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))
