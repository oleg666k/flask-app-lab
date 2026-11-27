from flask import (
    render_template,
    redirect,
    url_for,
    flash,
    request,
    abort,
    jsonify,
    Response
)

from flask_login import (
    login_required,
    current_user
)

from sqlalchemy import or_
from markupsafe import Markup

import markdown
import bleach

from .. import db
from ..users.models import User, Profile, follows
from ..users.forms import ActionForm

from . import post_bp
from .models import Post, Tag, Comment

from .forms import (
    PostForm,
    CommentForm,
    ProfileForm,
    DeletePostForm
)

# Перевіряємо право редагування або видалення
def can_manage(user_id):

    return (
        current_user.is_authenticated
        and (
            current_user.id == user_id
            or current_user.is_admin
        )
    )

# Отримуємо пост із перевіркою доступу
def get_post(id):
    post = db.get_or_404(Post, id)
    if not post.is_active and not can_manage(post.user_id):
        abort(404)
    return post

def validate_action():

    if not ActionForm().validate_on_submit():
        abort(400)

# Сортування та пагінація постів
def paginate_posts(stmt):

    stmt = stmt.order_by(Post.posted.desc(), Post.id.desc() )
    return db.paginate(stmt,per_page=5, max_per_page=5,error_out=False)


def render_content(content):

    html = markdown.markdown(content)

    safe_html = bleach.clean(
        html,
        tags=[
            "p", "br", "strong", "em",
            "h1", "h2", "h3",
            "ul", "ol", "li",
            "blockquote", "code", "pre",
            "a", "hr"
        ],
        attributes={
            "a": ["href", "title"]
        },
        protocols=["http", "https", "mailto"],
        strip=True
    )

    return Markup(safe_html)

# Отримання вибраних тегів
def selected_tags(form):

    return db.session.scalars(
        db.select(Tag).where(
            Tag.id.in_(form.tags.data)
        )
    ).all()

# Стрічка публікацій
@post_bp.route("/")
@post_bp.route("")
def list_posts():

    stmt = db.select(Post).where(
        Post.is_active.is_(True)
    )

    pagination = paginate_posts(stmt)

    return render_template(
        "posts/all_posts.html",
        posts=pagination.items,
        pagination=pagination,
        heading="Усі публікації",
        endpoint="posts.list_posts"
    )


# Персоналізована стрічка
@post_bp.route("/feed")
@login_required
def feed():

    followed_ids = db.select(
        follows.c.followed_id
    ).where(
        follows.c.follower_id == current_user.id
    )

    stmt = db.select(Post).where(
        Post.is_active.is_(True),

        or_(
            Post.user_id == current_user.id,
            Post.user_id.in_(followed_ids)
        )
    )

    pagination = paginate_posts(stmt)

    return render_template(
        "posts/all_posts.html",
        posts=pagination.items,
        pagination=pagination,
        heading="Моя стрічка",
        endpoint="posts.feed"
    )

# CRUD публікацій
@post_bp.route("/create", methods=["GET", "POST"])
@login_required
def create_post():
    form = PostForm()
    if form.validate_on_submit():
        post = Post(
            title=form.title.data.strip(),
            content=form.content.data.strip(),
            category=form.category.data,
            posted=form.publish_date.data,
            is_active=form.enabled.data,
            user_id=current_user.id,
            image_data=form.processed_image
        )

        post.tags = selected_tags(form)
        db.session.add(post)
        db.session.commit()
        flash("Публікацію створено!", "success")
        return redirect(
            url_for("posts.detail_post", id=post.id)
        )

    return render_template("posts/add_post.html",form=form,title="Створити публікацію",post=None)


@post_bp.route("/<int:id>")
def detail_post(id):

    post = get_post(id)

    comments = db.session.scalars(
        db.select(Comment)
        .where(Comment.post_id == id)
        .order_by(Comment.created_at, Comment.id)
    ).all()

    return render_template(
        "posts/detail_post.html",
        post=post,
        comments=comments,
        form=CommentForm(),
        rendered_content=render_content(post.content),
        can_manage=can_manage
    )


@post_bp.route("/<int:id>/update",methods=["GET", "POST"])
@login_required
def update_post(id):
    post = get_post(id)
    if not can_manage(post.user_id):
        abort(403)
    form = PostForm(obj=post)

    if request.method == "GET":
        form.tags.data = [tag.id for tag in post.tags]
        form.enabled.data = post.is_active
        form.publish_date.data = post.posted

    if form.validate_on_submit():
        post.title = form.title.data.strip()
        post.content = form.content.data.strip()
        post.category = form.category.data
        post.posted = form.publish_date.data
        post.is_active = form.enabled.data

        post.tags = selected_tags(form)

        # Нове зображення має пріоритет
        if form.processed_image is not None:
            post.image_data = form.processed_image

        elif form.remove_image.data:
            post.image_data = None

        db.session.commit()

        flash("Публікацію оновлено!", "success")

        return redirect(url_for("posts.detail_post", id=post.id))

    return render_template("posts/add_post.html",form=form,title="Редагувати публікацію",post=post)


@post_bp.route("/<int:id>/delete",methods=["GET", "POST"])
@login_required
def delete_post(id):

    post = get_post(id)
    if not can_manage(post.user_id):
        abort(403)
    form = DeletePostForm()

    if form.validate_on_submit():
        db.session.delete(post)
        db.session.commit()
        flash("Публікацію видалено!", "success")
        return redirect(url_for("posts.list_posts"))

    return render_template("posts/delete_confirm.html",
        post=post,
        form=form
)
# Отримання зображення з бази даних
@post_bp.route("/<int:id>/image")
def post_image(id):
    post = get_post(id)

    if not post.image_data:
        abort(404)

    response = Response( post.image_data,mimetype="image/jpeg")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "private, no-store"

    return response

# Профілі користувачів

@post_bp.route("/user/<int:user_id>")
def user_profile(user_id):
    user = db.get_or_404(User, user_id)
    stmt = db.select(Post).where(
        Post.user_id == user.id)

    if not can_manage(user.id):
        stmt = stmt.where(
            Post.is_active.is_(True) )

    pagination = paginate_posts(stmt)

    return render_template(
        "posts/user_profile.html",
        user=user,
        posts=pagination.items,
        pagination=pagination
    )
@post_bp.route(
    "/profile/edit",
    methods=["GET", "POST"])
@login_required
def edit_profile():

    form = ProfileForm(
        obj=current_user.profile)
    if form.validate_on_submit():
        profile = current_user.profile
        if profile is None:
            profile = Profile(
                user_id=current_user.id)
            db.session.add(profile)
        profile.display_name = (
            form.display_name.data or ""
        ).strip()

        profile.bio = (
            form.bio.data or ""
        ).strip()

        profile.location = (
            form.location.data or ""
        ).strip()

        db.session.commit()
        flash("Профіль оновлено!", "success")
        return redirect(
            url_for(
                "posts.user_profile",
                user_id=current_user.id
            )
        )

    return render_template(
        "posts/edit_profile.html",
        form=form)

# Підписки та відписки
@post_bp.route(
    "/user/<int:user_id>/follow",
    methods=["POST"])
@login_required
def follow_user(user_id):
    validate_action()
    user = db.get_or_404(User, user_id)
    if user.id == current_user.id:
        abort(400)
    if user not in current_user.following:
        current_user.following.append(user)
        db.session.commit()
        flash(
            f"Ви підписалися на {user.username}",
            "success" )
    return redirect(
        url_for(
            "posts.user_profile",
            user_id=user.id))


@post_bp.route(
    "/user/<int:user_id>/unfollow",
    methods=["POST"])
@login_required
def unfollow_user(user_id):
    validate_action()
    user = db.get_or_404(User, user_id)
    if user in current_user.following:
        current_user.following.remove(user)
        db.session.commit()
        flash(
            f"Ви відписалися від {user.username}",
            "info")
    return redirect(
        url_for(
            "posts.user_profile",
            user_id=user.id))

# REST API для лайків
@post_bp.route(
    "/api/<int:id>/like",
    methods=["POST", "DELETE"])
def toggle_like(id):
    if not current_user.is_authenticated:
        return jsonify(
            error="Login required"
        ), 401

    if not ActionForm().validate_on_submit():
        return jsonify(
            error="Invalid CSRF token"
        ), 400
    post = db.session.get(Post, id)
    if post is None or (
        not post.is_active
        and not can_manage(post.user_id)
    ):
        return jsonify(
            error="Post not found"
        ), 404
    if request.method == "POST":
        if current_user not in post.liked_by:
            post.liked_by.append(current_user)

    elif request.method == "DELETE":
        if current_user in post.liked_by:
            post.liked_by.remove(current_user)

    db.session.commit()
    return jsonify(
        liked=current_user in post.liked_by,
        likes=len(post.liked_by))

# Коментарі
@post_bp.route(
    "/<int:id>/comment",
    methods=["POST"])
@login_required
def add_comment(id):
    post = get_post(id)
    form = CommentForm()

    if form.validate_on_submit():
        comment = Comment(
            text=form.text.data.strip(),
            user_id=current_user.id,
            post_id=post.id)
        
        db.session.add(comment)
        db.session.commit()
        flash("Коментар додано!", "success")

    else:

        flash(
            "Введіть коментар до 1000 символів.",
            "error"
        )
    return redirect(
        url_for("posts.detail_post", id=post.id)
    )

@post_bp.route(
    "/comment/<int:comment_id>/edit",
    methods=["GET", "POST"])
@login_required
def edit_comment(comment_id):

    comment = db.get_or_404(
        Comment,
        comment_id )

    if not can_manage(comment.user_id):
        abort(403)

    get_post(comment.post_id)
    form = CommentForm(obj=comment)
    if form.validate_on_submit():
        comment.text = form.text.data.strip()
        db.session.commit()
        flash("Коментар оновлено!", "success")
        return redirect(
            url_for(
                "posts.detail_post",
                id=comment.post_id
            )
        )
    return render_template(
        "posts/edit_comment.html",
        form=form,
        comment=comment)
@post_bp.route(
    "/comment/<int:comment_id>/delete",
    methods=["POST"])
@login_required
def delete_comment(comment_id):
    validate_action()
    comment = db.get_or_404(
        Comment,
        comment_id)

    if not can_manage(comment.user_id):
        abort(403)
    get_post(comment.post_id)
    post_id = comment.post_id
    db.session.delete(comment)
    db.session.commit()
    flash("Коментар видалено!", "success")
    return redirect(
        url_for("posts.detail_post", id=post_id))

# Пошук
@post_bp.route("/search")
def search():

    q = request.args.get(
        "q", ""
    ).strip()[:150]
    kind = request.args.get(
        "type", "posts")
    if kind == "users":
        stmt = (
            db.select(User)
            .outerjoin(Profile)
            .order_by(User.username, User.id))
        if q:

            stmt = stmt.where(
                or_(
                    User.username.contains(
                        q, autoescape=True
                    ),
                    Profile.display_name.contains(
                        q, autoescape=True
                    )
                )
            )

    else:
        kind = "posts"
        stmt = db.select(Post).where(
            Post.is_active.is_(True)
        )
        if q:
            stmt = stmt.where(
                or_(
                    Post.title.contains(
                        q, autoescape=True
                    ),
                    Post.content.contains(
                        q, autoescape=True
                    )
                )
            )

        stmt = stmt.order_by(
            Post.posted.desc(),
            Post.id.desc()
        )
    pagination = db.paginate(
        stmt,
        per_page=5,
        max_per_page=5,
        error_out=False
    )
    return render_template(
        "posts/search.html",
        pagination=pagination,
        q=q,
        kind=kind
    )

# Адміністративна панель
@post_bp.route("/admin")
@login_required
def admin_panel():

    if not current_user.is_admin:
        abort(403)
    users = db.session.scalars(
        db.select(User).order_by(User.id)
    ).all()
    posts = db.session.scalars(
        db.select(Post).order_by(Post.id.desc())
    ).all()
    comments = db.session.scalars(
        db.select(Comment).order_by(Comment.id.desc())
    ).all()
    return render_template(
        "posts/admin.html",
        users=users,
        posts=posts,
        comments=comments
    )

@post_bp.route(
    "/admin/<kind>/<int:item_id>/delete",
    methods=["POST"])
@login_required
def admin_delete(kind, item_id):

    if not current_user.is_admin:
        abort(403)
    validate_action()
    models = {
        "users": User,
        "posts": Post,
        "comments": Comment}
    model = models.get(kind)
    if model is None:
        abort(404)
    item = db.get_or_404(model, item_id)

    # Забороняємо видалення адміністраторів
    if kind == "users" and item.is_admin:
        abort(403)

    db.session.delete(item)
    db.session.commit()
    flash("Запис видалено.", "success")
    return redirect(
        url_for("posts.admin_panel")
    )