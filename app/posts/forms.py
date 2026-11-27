from datetime import datetime
from io import BytesIO
from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import (StringField, TextAreaField,BooleanField,SelectField,SelectMultipleField, SubmitField, DateTimeLocalField)
from wtforms.validators import (DataRequired,Length,Optional,ValidationError)
from PIL import Image, ImageOps
from .. import db
from .models import Tag

# Перевірка та обробка зображень
def process_image(file):

    with Image.open(file.stream) as original:

        if original.format not in ("JPEG", "PNG", "WEBP"):
            raise ValueError("Unsupported image format")
        if original.width * original.height > 20_000_000:
            raise ValueError("Image is too large")
        image = ImageOps.exif_transpose(original)

        # Зменшуємо великі фотографії
        image.thumbnail((1600, 1600))

        # Перетворюємо на JPEG
        image = image.convert("RGB")
        output = BytesIO()
        image.save(output,format="JPEG", quality=85)

        return output.getvalue()

class PostForm(FlaskForm):

    title = StringField("Заголовок",validators=[DataRequired(),Length(max=150)])
    content = TextAreaField("Текст публікації",validators=[DataRequired(),Length(max=10000)])
    category = SelectField( "Категорія",choices=[("news", "Новини"),("publication", "Публікації"),("tech", "Технології"),("other", "Інше")],validators=[DataRequired()])
    enabled = BooleanField("Опублікувати",default=True)
    publish_date = DateTimeLocalField("Дата публікації",format="%Y-%m-%dT%H:%M",default=datetime.now,validators=[DataRequired()])
    tags = SelectMultipleField("Теги", coerce=int)
    image = FileField("Зображення",validators=[ Optional(),FileAllowed(["jpg", "jpeg", "png", "webp"],"Оберіть JPG, PNG або WEBP." )])

    remove_image = BooleanField( "Видалити попереднє зображення")
    submit = SubmitField("Зберегти")
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        tags = db.session.scalars( db.select(Tag).order_by(Tag.name)).all()
        self.tags.choices = [ (tag.id, tag.name) for tag in tags ]
        self.processed_image = None

    def validate_image(self, field):
        if not field.data:
            return
        
        try:self.processed_image = process_image(field.data)

        except ( OSError,ValueError,Image.DecompressionBombError):
            raise ValidationError("Некоректне або занадто велике зображення.")

class CommentForm(FlaskForm):
    text = TextAreaField("Коментар",validators=[ DataRequired(), Length(min=1, max=1000)])
    submit = SubmitField("Зберегти коментар")

class ProfileForm(FlaskForm):
    display_name = StringField("Відображуване ім'я", validators=[ Optional(), Length(max=80)])
    bio = TextAreaField("Про себе",validators=[ Optional(), Length(max=500)])
    location = StringField( "Місто",validators=[Optional(),Length(max=100)])
    submit = SubmitField("Зберегти профіль")

class DeletePostForm(FlaskForm):
    submit = SubmitField("Видалити пост")