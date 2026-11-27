// отримати елементи сторінки
const form = document.getElementById("like-form");
const button = document.getElementById("like-button");
const label = document.getElementById("like-label");
const count = document.getElementById("like-count");
const errorText = document.getElementById("like-error");

// перевірка наявність кнопки лайка
if (form && button) {

    button.addEventListener("click", async () => {
        button.disabled = true;
        errorText.textContent = "";
        // перевірка чи вже поставлено лайк
        const liked = button.dataset.liked === "true";

        try {
            // запит
            const response = await fetch(form.action, {
                method: liked ? "DELETE" : "POST",
                body: new FormData(form),
                headers: {
                    "Accept": "application/json"
                }
            });

            if (!response.ok) {
                throw new Error("Request failed");
            }
            const data = await response.json();
            // оновити стан кнопки
            button.dataset.liked = String(data.liked);
            // оновити кількість лайків
            count.textContent = data.likes;
            // Змінюємо сердечко якщо лайк є
            label.textContent = data.liked ? "❤️" : "🤍";
        } catch (error) {
            errorText.textContent = "Не вдалося оновити лайк.";console.error(error);
        } finally {
            button.disabled = false;
        }
    });
}