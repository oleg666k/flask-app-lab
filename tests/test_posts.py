import unittest

from datetime import datetime
from io import BytesIO

from PIL import Image

from app import create_app, db
from app.users.models import User
from app.posts.models import Post, Comment


class PostTestCase(unittest.TestCase):

    def setUp(self):

        self.app = create_app("testing")
        self.client = self.app.test_client()

        # Створюємо окрему тестову БД
        with self.app.app_context():

            db.create_all()

            db.session.add_all([

                User(
                    username="alex",
                    email="alex@example.com",
                    password="test-password"
                ),

                User(
                    username="max",
                    email="max@example.com",
                    password="test-password"
                ),

                User(
                    username="admin",
                    email="admin@example.com",
                    password="test-password",
                    role="admin"
                )

            ])

            db.session.commit()

    def tearDown(self):

        with self.app.app_context():

            db.session.remove()
            db.drop_all()

    # Імітуємо авторизовану сесію
    def login(self, user_id=1):

        with self.client.session_transaction() as session:

            session.clear()
            session["_user_id"] = str(user_id)
            session["_fresh"] = True

    # Дані форми публікації
    def post_data(self):

        return {
            "title": "Test Post",
            "content": "Test content",
            "category": "tech",
            "publish_date": "2026-11-20T12:00",
            "enabled": "y"
        }

    # Допоміжне створення поста
    def create_test_post(
        self,
        user_id=1,
        title="Test Post",
        is_active=True
    ):

        with self.app.app_context():

            post = Post(
                title=title,
                content="Test content",
                category="tech",
                posted=datetime.now(),
                user_id=user_id,
                is_active=is_active
            )

            db.session.add(post)
            db.session.commit()

            return post.id

    # 1. Гість не може створювати пости
    def test_guest_cannot_create_post(self):

        response = self.client.post(
            "/post/create",
            data=self.post_data()
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.location)

    # 2. Створення поста
    def test_create_post(self):

        self.login()

        response = self.client.post(
            "/post/create",
            data=self.post_data()
        )

        self.assertEqual(response.status_code, 302)

        with self.app.app_context():

            post = Post.query.first()

            self.assertIsNotNone(post)
            self.assertEqual(post.title, "Test Post")
            self.assertEqual(post.user_id, 1)

    # 3. Неможливо підмінити автора
    def test_author_protection(self):

        self.login(1)

        data = self.post_data()
        data["author_id"] = "2"

        self.client.post("/post/create", data=data)

        with self.app.app_context():

            post = Post.query.first()

            self.assertEqual(post.user_id, 1)

    # 4. Некоректна форма
    def test_invalid_post(self):

        self.login()

        data = self.post_data()
        data["title"] = ""

        response = self.client.post(
            "/post/create",
            data=data
        )

        self.assertEqual(response.status_code, 200)

        with self.app.app_context():

            self.assertEqual(Post.query.count(), 0)

    # 5. Перегляд постів
    def test_list_posts(self):

        self.create_test_post(
            title="Visible Post"
        )

        self.create_test_post(
            title="Hidden Post",
            is_active=False
        )

        response = self.client.get("/post")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Visible Post", response.data)
        self.assertNotIn(b"Hidden Post", response.data)

    # 6. Детальна сторінка
    def test_detail_post(self):

        post_id = self.create_test_post()

        response = self.client.get(
            f"/post/{post_id}"
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Test Post", response.data)

    # 7. Оновлення власного поста
    def test_update_post(self):

        self.login(1)

        post_id = self.create_test_post()

        data = self.post_data()
        data["title"] = "Updated Post"

        response = self.client.post(
            f"/post/{post_id}/update",
            data=data
        )

        self.assertEqual(response.status_code, 302)

        with self.app.app_context():

            post = db.session.get(Post, post_id)

            self.assertEqual(post.title, "Updated Post")

    # 8. Заборона редагування чужого поста
    def test_update_permission(self):

        post_id = self.create_test_post(user_id=1)

        self.login(2)

        response = self.client.get(
            f"/post/{post_id}/update"
        )

        self.assertEqual(response.status_code, 403)

    # 9. Видалення власного поста
    def test_delete_post(self):

        post_id = self.create_test_post()

        self.login(1)

        response = self.client.post(
            f"/post/{post_id}/delete"
        )

        self.assertEqual(response.status_code, 302)

        with self.app.app_context():

            self.assertIsNone(
                db.session.get(Post, post_id)
            )

    # 10. Публікацію не знайдено
    def test_not_found(self):

        response = self.client.get("/post/999")

        self.assertEqual(response.status_code, 404)

    # 11. Лайки через REST API
    def test_like(self):

        self.login(2)

        post_id = self.create_test_post()

        response = self.client.post(
            f"/post/api/{post_id}/like"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["likes"], 1)
        self.assertTrue(response.json["liked"])

        response = self.client.delete(
            f"/post/api/{post_id}/like"
        )

        self.assertEqual(response.json["likes"], 0)
        self.assertFalse(response.json["liked"])

    # 12. Додавання коментаря
    def test_comment(self):

        self.login(2)

        post_id = self.create_test_post()

        response = self.client.post(
            f"/post/{post_id}/comment",
            data={"text": "Nice post!"}
        )

        self.assertEqual(response.status_code, 302)

        with self.app.app_context():

            comment = Comment.query.first()

            self.assertEqual(comment.text, "Nice post!")
            self.assertEqual(comment.user_id, 2)

    # 13. Підписка та персональна стрічка
    def test_follow_and_feed(self):

        self.create_test_post(
            user_id=1,
            title="Alex Post"
        )

        self.create_test_post(
            user_id=3,
            title="Admin Post"
        )

        self.login(2)

        self.client.post("/post/user/1/follow")

        response = self.client.get("/post/feed")

        self.assertIn(b"Alex Post", response.data)
        self.assertNotIn(b"Admin Post", response.data)

        self.client.post("/post/user/1/unfollow")

        response = self.client.get("/post/feed")

        self.assertNotIn(b"Alex Post", response.data)

    # 14. Редагування профілю
    def test_edit_profile(self):

        self.login(1)

        response = self.client.post(
            "/post/profile/edit",
            data={
                "display_name": "Alex",
                "bio": "Python developer",
                "location": "Ukraine"
            }
        )

        self.assertEqual(response.status_code, 302)

        with self.app.app_context():

            user = db.session.get(User, 1)

            self.assertEqual(
                user.profile.bio,
                "Python developer"
            )

    # 15. Пошук публікації
    def test_search(self):

        self.create_test_post(
            title="Python Tutorial"
        )

        self.create_test_post(
            title="Gaming News"
        )

        response = self.client.get(
            "/post/search?q=Python&type=posts"
        )

        self.assertIn(b"Python Tutorial", response.data)
        self.assertNotIn(b"Gaming News", response.data)

    # 16. Пагінація
    def test_pagination(self):

        for number in range(6):

            self.create_test_post(
                title=f"Post number {number}"
            )

        response = self.client.get("/post?page=1")

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.data.count(b"<article"),
            5
        )

        response = self.client.get("/post?page=2")

        self.assertEqual(
            response.data.count(b"<article"),
            1
        )

    # 17. Захист адміністративної панелі
    def test_admin_permissions(self):

        self.login(1)

        response = self.client.get("/post/admin")

        self.assertEqual(response.status_code, 403)

        self.login(3)

        response = self.client.get("/post/admin")

        self.assertEqual(response.status_code, 200)

    # 18. Завантаження зображення
    def test_upload_image(self):

        self.login(1)

        buffer = BytesIO()

        Image.new(
            "RGB",
            (100, 100),
            "blue"
        ).save(buffer, format="PNG")

        buffer.seek(0)

        data = self.post_data()

        data["image"] = (
            buffer,
            "test.png"
        )

        response = self.client.post(
            "/post/create",
            data=data,
            content_type="multipart/form-data"
        )

        self.assertEqual(response.status_code, 302)

        with self.app.app_context():

            post = Post.query.first()

            self.assertIsNotNone(post.image_data)


if __name__ == "__main__":
    unittest.main()