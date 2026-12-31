# Dadom Arenda

Telegram-бот и мини-приложение: квартиры, договоры, оплаты, долги, счётчики, приход и расход, долги с людьми, отчёт, напоминания и ежедневная сводка.

## Быстрая установка

```bash
git clone https://github.com/dadamirzayev-source/dadom-arenda /root/arenda && bash /root/arenda/install.sh
```
Обновление: `cd /root/arenda && git pull && bash install.sh`. Настройки и данные сохраняются.

Скрипт спросит токен и Telegram ID, запустит программу и добавит адрес в Caddy. Ниже то же самое вручную.

## Помощник и голос
Подходит ключ OpenAI (`sk-...`) или Gemini API. Подключить или сменить: `bash ai-key.sh`, сервис определится по ключу. Без ключа всё остальное работает как обычно.
- Помощник читает базу через готовые функции, а записывает только после кнопки «Верно».
- В OpenAI или Google уходят вопрос, голос и те данные, которые нужны для ответа. Переписка хранится у вас 30 дней.
- В `.env` можно указать другую модель `AI_MODEL` и `AI_DAILY_LIMIT` (вопросов в день, сначала 100).
- Отключить: удалить строку `AI_KEY` из `.env`, затем `docker compose up -d`.

## Установка на VPS вручную

Нужен Ubuntu или Debian с доступом по SSH. На сервере уже есть ваши проекты, поэтому на шаге 4 меняйте только то, что указано.

### 1. Бот
1. В Telegram откройте @BotFather, отправьте `/newbot`, задайте имя.
2. Сохраните токен у себя. В чаты его не отправляйте.
3. Узнайте Telegram ID, свой и отца. Проще всего через бот @userinfobot. После запуска это покажет и ваш бот по команде `/id`.

### 2. Адрес (домен)
Telegram открывает мини-приложения только по HTTPS, поэтому нужен домен. Купленный подойдёт любой. Бесплатный вариант для начала:
1. Зайдите на https://www.duckdns.org и создайте имя, например `dadom-arenda`.
2. Впишите IP вашего сервера и нажмите update ip.
3. Ваш адрес: `dadom-arenda.duckdns.org`.

### 3. Программа
```bash
ssh ПОЛЬЗОВАТЕЛЬ@IP_СЕРВЕРА
docker compose version || curl -fsSL https://get.docker.com | sudo sh
```
Загрузите архив со своего компьютера (команда выполняется у вас, не на сервере):
```bash
scp arenda.zip ПОЛЬЗОВАТЕЛЬ@IP_СЕРВЕРА:~
```
На сервере:
```bash
sudo apt install -y unzip && unzip arenda.zip && cd arenda
cp .env.example .env && chmod 600 .env
nano .env
```
Заполните все строки, сохраните: Ctrl+O, Enter, Ctrl+X.

### 4. Запуск и HTTPS
```bash
sudo docker compose up -d --build
curl http://127.0.0.1:8091/health      # ответ: {"ok":true}
```

**Если на сервере уже работает Caddy.** Сначала копия, затем строки из `deploy/Caddyfile.txt` в конец файла:
```bash
sudo cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.bak
sudo nano /etc/caddy/Caddyfile
sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
sudo systemctl reload caddy
```
Перезагружайте Caddy только после успешной проверки `validate`. Сертификат он получит сам.

**Если работает nginx:**
```bash
sudo cp deploy/nginx.conf /etc/nginx/sites-available/arenda
sudo nano /etc/nginx/sites-available/arenda      # впишите свой домен
sudo ln -s /etc/nginx/sites-available/arenda /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d ВАШ_ДОМЕН
```

### 5. Проверка
```bash
curl https://ВАШ_ДОМЕН/health        # ответ: {"ok":true}
sudo docker compose logs -f app      # выход: Ctrl+C
```
Затем вы и отец отправляете боту `/start`. Бот не может писать первым, поэтому без этого сводка не придёт. Откройте приложение, в «Настройках» укажите телефон отца.

## Первый запуск с настоящими квартирами
1. Добавьте квартиру, нажмите «Сдать в аренду».
2. Для человека, который уже живёт, поставьте настоящую дату начала. Старых долгов не появится: начисления идут с ближайшего дня оплаты.
3. Отправьте арендатору ссылку. Он поделится номером, и бот сверит его с договором.

## Обслуживание
| Что | Команда в папке `arenda` |
|---|---|
| Состояние | `sudo docker compose ps` |
| Журнал | `sudo docker compose logs --tail 100 app` |
| Перезапуск | `sudo docker compose restart app` |
| Обновление | заменить файлы, кроме `.env` и `backups`, затем команда `up` из шага 4 |

Копии базы и фото лежат в `backups`, за 14 дней. Они на том же сервере, поэтому время от времени скачивайте их к себе:
```bash
scp -r ПОЛЬЗОВАТЕЛЬ@IP_СЕРВЕРА:~/arenda/backups ./
```
Восстановить базу (текущие данные заменятся):
```bash
sudo docker compose stop app
sudo docker compose exec -T db pg_restore -U arenda -d arenda --clean --if-exists < backups/db-ДАТА.dump
sudo docker compose start app
```

## Как считаются деньги
- Цена до 10 000 включительно считается долларами, больше считается сумами. Валюту можно сменить при сдаче; у действующего договора она не меняется.
- Каждый месяц в день оплаты появляется начисление. 31 число в коротком месяце переносится на последний день.
- Деньги закрывают сначала самый старый долг. Лишнее идёт в счёт следующего месяца.
- После даты окончания договора начислений нет, пока отец не продлит его. Сводка напоминает об этом каждый день.
- Залог в доход и долг не входит. Удержанная при выезде часть сначала закрывает долг.

- Деньги, данные в долг и взятые в долг, в приход и расход не входят: в отчёте они показаны отдельно.
- Сумы и доллары нигде не складываются.

## Для разработчика
`app/logic.py` расчёты, `app/actions.py` оплаты и завершение, `app/api.py` приложение, `app/bot.py` бот, `app/jobs.py` напоминания, `web/src` экраны.

Тесты стирают базу, на которую указывают, поэтому нужна отдельная пустая:
```bash
pip install -r requirements-dev.txt
TEST_DATABASE_URL=postgresql+asyncpg://postgres@127.0.0.1:5432/arenda_test pytest
```
Изменили `web/src`: `cd web && npm ci && npm run build`, затем `up -d --build`.

Изменили `app/models.py`: `alembic revision --autogenerate -m "что изменилось"`.
