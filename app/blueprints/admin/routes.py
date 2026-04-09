"""Admin blueprint routes."""
from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from functools import wraps

from . import admin_bp
from ...extensions import db
from ...models.user import User
from ...models.route import Route
from ...models.booking import Booking
from ...models.review import Review


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash("Admin access required.", "danger")
            return redirect(url_for("rides.index"))
        return f(*args, **kwargs)
    return decorated


@admin_bp.route("/")
@login_required
@admin_required
def dashboard():
    stats = {
        "total_users": User.query.count(),
        "total_riders": User.query.filter_by(is_rider=True).count(),
        "total_routes": Route.query.count(),
        "active_routes": Route.query.filter_by(status="active").count(),
        "total_bookings": Booking.query.count(),
        "confirmed_bookings": Booking.query.filter_by(status="confirmed").count(),
        "total_reviews": Review.query.count(),
    }
    recent_users = User.query.order_by(User.created_at.desc()).limit(5).all()
    recent_routes = Route.query.order_by(Route.created_at.desc()).limit(5).all()
    return render_template("admin/dashboard.html", stats=stats, recent_users=recent_users, recent_routes=recent_routes)


@admin_bp.route("/users")
@login_required
@admin_required
def users():
    page = request.args.get("page", 1, type=int)
    users_q = User.query.order_by(User.created_at.desc()).paginate(page=page, per_page=20)
    return render_template("admin/users.html", users=users_q)


@admin_bp.route("/routes")
@login_required
@admin_required
def routes():
    page = request.args.get("page", 1, type=int)
    routes_q = Route.query.order_by(Route.created_at.desc()).paginate(page=page, per_page=20)
    return render_template("admin/routes.html", routes=routes_q)


@admin_bp.route("/users/<int:user_id>/toggle-admin", methods=["POST"])
@login_required
@admin_required
def toggle_admin(user_id):
    user = User.query.get_or_404(user_id)
    user.is_admin = not user.is_admin
    db.session.commit()
    flash(f"Admin status for {user.name} updated.", "info")
    return redirect(url_for("admin.users"))


@admin_bp.route("/routes/<int:route_id>/cancel", methods=["POST"])
@login_required
@admin_required
def force_cancel_route(route_id):
    route = Route.query.get_or_404(route_id)
    route.status = "cancelled"
    db.session.commit()
    flash(f"Route #{route_id} cancelled by admin.", "info")
    return redirect(url_for("admin.routes"))
