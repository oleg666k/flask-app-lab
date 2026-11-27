from datetime import datetime

from sqlalchemy import (String,Text,DateTime,Enum, Boolean,ForeignKey,LargeBinary,true)

from sqlalchemy.orm import (Mapped,mapped_column,relationship)

from .. import db
from ..users.models import User


# Зв'язок між постами та тегами
post_tags = db.Table(
    "post_tags",

    db.Column("post_id",db.Integer,db.ForeignKey("posts.id"), primary_key=True),

    db.Column("tag_id",db.Integer,db.ForeignKey("tags.id"),primary_key=True)
)


# Зв'язок між користувачами та лайками
likes = db.Table(
    "likes",

    db.Column("user_id",db.Integer,db.ForeignKey("users.id"),primary_key=True ),

    db.Column("post_id", db.Integer,db.ForeignKey("posts.id"),primary_key=True)
)


class Post(db.Model):

    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(primary_key=True)

    title: Mapped[str] = mapped_column(String(150),nullable=False)

    content: Mapped[str] = mapped_column(Text,nullable=False)

    posted: Mapped[datetime] = mapped_column(DateTime,nullable=False,default=datetime.utcnow)

    category: Mapped[str] = mapped_column(
        Enum(
            "news",
            "publication",
            "tech",
            "other",
            name="post_category"
        ),
        nullable=False,default="other")

    is_active: Mapped[bool] = mapped_column(Boolean,nullable=False,default=True, server_default=true())

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"),nullable=False)

    # Зображення зберігається у базі даних
    image_data: Mapped[bytes | None] = mapped_column(LargeBinary,nullable=True,deferred=True)

    # Автор публікації
    user: Mapped["User"] = relationship(back_populates="posts")

    # Теги публікації
    tags: Mapped[list["Tag"]] = relationship(secondary=post_tags, back_populates="posts")

    # Коментарі публікації
    comments: Mapped[list["Comment"]] = relationship(back_populates="post",cascade="all, delete-orphan")

    # Користувачі, які поставили лайк
    liked_by: Mapped[list["User"]] = relationship(secondary=likes,back_populates="liked_posts")

    def __repr__(self):
        return f"<Post {self.id}: {self.title}>"


class Tag(db.Model):

    __tablename__ = "tags"

    id: Mapped[int] = mapped_column(primary_key=True)

    name: Mapped[str] = mapped_column(String(50),unique=True,nullable=False)

    posts: Mapped[list["Post"]] = relationship(secondary=post_tags,back_populates="tags")

    def __repr__(self):
        return f"<Tag {self.name}>"


# Модель коментаря
class Comment(db.Model):

    __tablename__ = "comments"

    id: Mapped[int] = mapped_column(primary_key=True)

    text: Mapped[str] = mapped_column(Text,nullable=False )

    created_at: Mapped[datetime] = mapped_column( DateTime,  default=datetime.utcnow, nullable=False)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"),nullable=False)

    post_id: Mapped[int] = mapped_column(ForeignKey("posts.id"),nullable=False)

    user: Mapped["User"] = relationship(back_populates="comments" )

    post: Mapped["Post"] = relationship(back_populates="comments")