from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from flask_login import UserMixin
from werkzeug.security import check_password_hash

from .. import db, bcrypt, login_manager


# Проміжна таблиця підписок
follows = db.Table(
    "follows",

    db.Column("follower_id",db.Integer, db.ForeignKey("users.id"),primary_key=True),

    db.Column("followed_id",db.Integer,db.ForeignKey("users.id"), primary_key=True)
)


class User(db.Model, UserMixin):

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)

    username: Mapped[str] = mapped_column(    String(50), unique=True, nullable=False)

    email: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)

    password: Mapped[str] = mapped_column(String(255), nullable=False)

    # Роль користувача
    role: Mapped[str] = mapped_column(String(20),default="user",server_default="user",nullable=False)

    # Один користувач  багато постів
    posts: Mapped[list["Post"]] = relationship(back_populates="user",cascade="all, delete-orphan")

    # 1 користувач  1 профіль
    profile: Mapped["Profile | None"] = relationship(back_populates="user",cascade="all, delete-orphan",uselist=False)

    following: Mapped[list["User"]] = relationship("User",secondary=follows,primaryjoin=id == follows.c.follower_id,secondaryjoin=id == follows.c.followed_id, back_populates="followers" )

    #  підписники
    followers: Mapped[list["User"]] = relationship("User",secondary=follows, primaryjoin=id == follows.c.followed_id, secondaryjoin=id == follows.c.follower_id, back_populates="following")

    # Коментарі 
    comments: Mapped[list["Comment"]] = relationship(back_populates="user", cascade="all, delete-orphan")

    liked_posts: Mapped[list["Post"]] = relationship(secondary="likes",back_populates="liked_by")

    @property
    def is_admin(self):
        return self.role == "admin"

    # Хешування пароля
    def set_password(self, password):self.password = bcrypt.generate_password_hash(password).decode("utf-8")

    # Перевірка пароля
    def check_password(self, password):
        try:
            if self.password.startswith("$2"):
                return bcrypt.check_password_hash(self.password, password)

            if self.password.startswith(("scrypt:", "pbkdf2:")):
                return check_password_hash(self.password, password)

        except ValueError:
            return False
        
        return False
    def __repr__(self):
        return f"<User {self.username}>"
    
# Розширений профіль користувача
class Profile(db.Model):
    __tablename__ = "profiles"
    user_id: Mapped[int] = mapped_column(db.ForeignKey("users.id"),primary_key=True)
    display_name: Mapped[str] = mapped_column(String(80),default="")
    bio: Mapped[str] = mapped_column(Text,default="")
    location: Mapped[str] = mapped_column(String(100),default="")
    user: Mapped["User"] = relationship(back_populates="profile")

@login_manager.user_loader
def load_user(user_id):

    try:
        return db.session.get(User, int(user_id))

    except (ValueError, TypeError):
        return None