# IdeaSpell

Веб-платформа в магическом стиле, где идеи оформляются как «заклинания»: проверяются, получают QR-код и свидетельство, а затем развиваются по версиям.

**Открыть сайт: [ideaspell.mindrelay.tech](https://ideaspell.mindrelay.tech)**

Видео и подробное описание: [portfolio.mindrelay.tech/p/ideaspell](https://portfolio.mindrelay.tech/p/ideaspell)

**Стек:** Python · Django 5.2 · SQLite · HTML / CSS / JavaScript

![Главная](docs/screenshots/main.jpg)

## Как это работает

1. **Главная.** Три карты: «Прошлое» (мои идеи), «Настоящее» (новая идея), «Будущее» (капсула времени).
2. **Проверка.** Пять шагов: поля, не менее 50 символов, лишние знаки, язык, повторы букв. На первой ошибке проверка останавливается и подсвечивает место.
3. **Ассоциация.** Карта переворачивается, на обороте можно рисовать и добавить до пяти эмодзи.
4. **Регистрация.** Идея получает номер, QR-код и страницу-свидетельство с SHA-256 и PDF.
5. **Обмен.** Отдал идею — выбираешь одну из трёх закрытых карт и получаешь чужую: принять, развить или вернуть.
6. **Развитие.** Редактор показывает изменения по словам, поддерживает заметки Spell Note и файлы.
7. **Доска эволюции.** Все версии идеи цепочкой: что добавлено и что удалено.

Заклинание «Теневая личность» скрывает имя автора. Страница создания идеи переведена на казахский, русский и английский.

| Проверка | Ассоциация |
|---|---|
| ![](docs/screenshots/check.jpg) | ![](docs/screenshots/association.jpg) |
| **QR-печать** | **Развитие** |
| ![](docs/screenshots/qr.jpg) | ![](docs/screenshots/develop.jpg) |

**Цепочка версий**

![](docs/screenshots/versions.jpg)

## Запуск

```bash
python -m venv venv
venv\Scripts\activate          # Windows; Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Сайт: http://127.0.0.1:8000, админ-панель: `/admin/` (нужен `python manage.py createsuperuser`).
Для сервера задайте переменные окружения из `.env.example`.

Тесты: `python manage.py test`

## Установка на сервер (Ubuntu + nginx)

`deploy/install.sh` ставит gunicorn, службу systemd, сайт nginx и сертификат. Повторный запуск обновляет код, перед этим сохраняя копию базы.

Автор: **Ернат Маратұлы**
