#!/bin/bash
# Установка и обновление. Повторный запуск безопасен: настройки и данные сохраняются.
set -uo pipefail
cd "$(dirname "$0")" || exit 1
CADDY=${CADDY_DIR:-/etc/caddy}
PORT=8377
DOMAIN=arenda.188-227-106-113.sslip.io
stop() { echo; echo "ОСТАНОВКА: $1"; exit 1; }

if [ ! -f .env ]; then
  echo "Вставьте токен бота от BotFather и отправьте (на экране он не появится):"
  TOKEN=
  for _ in $(seq 8); do
    read -rs LINE || break
    # Берём сам токен, даже если вокруг него пробелы, текст или служебные символы терминала
    TOKEN=$(printf %s "$LINE" | grep -oE '[0-9]{6,}:[A-Za-z0-9_-]{30,}' | head -1)
    [ -n "$TOKEN" ] && break
    if [ -z "$(printf %s "$LINE" | tr -d '[:space:][:cntrl:]')" ]; then
      echo "Пришла пустая строка. Жду токен:"
    else
      echo "Получено знаков: ${#LINE}, но токена среди них нет. Он выглядит так: 1234567890:AAE... Попробуйте ещё раз:"
    fi
  done
  [ -n "$TOKEN" ] || stop "токен не получен. Запустите установку ещё раз."
  # Токен передаётся через ввод, а не в команде: так его не видно в списке процессов
  ANSWER=$(printf 'url = "https://api.telegram.org/bot%s/getMe"\n' "$TOKEN" | curl -sS -m 20 -K - 2>&1)
  [[ $ANSWER == *'"ok":true'* ]] || stop "Telegram не принял токен или не отвечает. Проверьте токен."
  echo "Бот найден: @$(printf %s "$ANSWER" | sed -E 's/.*"username":"([^"]+)".*/\1/')"
  echo "Введите ваш Telegram ID (только цифры):"
  ID=
  for _ in $(seq 8); do
    read -r LINE || break
    ID=$(printf %s "$LINE" | grep -oE '[0-9]{5,15}' | head -1)
    [ -n "$ID" ] && break
    echo "Нужны только цифры. Попробуйте ещё раз:"
  done
  [ -n "$ID" ] || stop "ID не получен. Запустите установку ещё раз."
  ss -ltn | grep -q ":$PORT " && stop "порт $PORT занят другим проектом."
  (umask 077; cat > .env <<ENV
BOT_TOKEN=$TOKEN
OWNER_ID=$ID
ADMIN_ID=$ID
DOMAIN=$DOMAIN
DB_PASSWORD=$(openssl rand -hex 24)
APP_PORT=$PORT
ENV
  ) || stop "не удалось записать настройки."
  echo "Настройки сохранены."
fi
# Ключ для паролей от кабинетов коммуналки. Лежит отдельно от базы и её копий
if ! grep -q '^VAULT_KEY=.' .env; then
  (umask 077; grep -v '^VAULT_KEY=' .env > .env.new; echo "VAULT_KEY=$(head -c 32 /dev/urandom | base64 | tr '+/' '-_')" >> .env.new; mv .env.new .env)
fi
PORT=$(sed -n 's/^APP_PORT=//p' .env); DOMAIN=$(sed -n 's/^DOMAIN=//p' .env)

# Кнопка «Обновить» в приложении: программа оставляет файл, служба сервера запускает update.sh
mkdir -p control/in control/out && chown 1000 control/in && chmod 755 control/out || stop "не удалось создать папку control."

echo "Запускаю программу, это займёт несколько минут..."
docker compose up -d --build || stop "Docker не смог запустить программу. Пришлите текст выше."
for _ in $(seq 45); do
  curl -fsS -m 3 "http://127.0.0.1:$PORT/health" >/dev/null 2>&1 && READY=1 && break
  sleep 2
done
if [ -z "${READY:-}" ]; then
  docker compose logs --tail 25 app
  stop "программа не отвечает. Пришлите текст выше."
fi
echo "Программа работает."
git rev-parse HEAD > control/out/version 2>/dev/null

UNITS=${UNIT_DIR:-/etc/systemd/system}
cat > "$UNITS/arenda-update.service" <<UNIT
[Unit]
Description=Dadom Arenda: обновление по кнопке
[Service]
Type=oneshot
Environment=HOME=/root
ExecStart=/bin/bash $PWD/update.sh
StandardOutput=append:/var/log/arenda-update.log
StandardError=append:/var/log/arenda-update.log
TimeoutStartSec=1800
UNIT
cat > "$UNITS/arenda-update.path" <<UNIT
[Unit]
Description=Dadom Arenda: ждёт кнопку «Обновить»
[Path]
PathExists=$PWD/control/in/request
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload && systemctl enable --now arenda-update.path >/dev/null 2>&1 || echo "Кнопка «Обновить» не включилась, обновляйте командой bash install.sh"

if ! grep -q "arenda.caddy" "$CADDY/Caddyfile"; then
  BACKUP="$CADDY/Caddyfile.before-arenda"
  cp -p "$CADDY/Caddyfile" "$BACKUP" || stop "не удалось сделать копию настроек Caddy."
  printf '%s {\n\tencode gzip\n\treverse_proxy 127.0.0.1:%s\n}\n' "$DOMAIN" "$PORT" > "$CADDY/arenda.caddy"
  printf '\nimport %s/arenda.caddy\n' "$CADDY" >> "$CADDY/Caddyfile"
  if ! caddy validate --config "$CADDY/Caddyfile" --adapter caddyfile >/tmp/arenda-caddy.log 2>&1 || ! systemctl reload caddy; then
    cp -p "$BACKUP" "$CADDY/Caddyfile"; rm -f "$CADDY/arenda.caddy"
    tail -5 /tmp/arenda-caddy.log
    stop "Caddy не принял новый адрес. Прежние настройки возвращены, другие сайты не затронуты."
  fi
  echo "Адрес добавлен, прежние настройки Caddy: $BACKUP"
fi

echo "Жду сертификат..."
for _ in $(seq 30); do
  if curl -fsS -m 5 "https://$DOMAIN/health" >/dev/null 2>&1; then
    echo; echo "ГОТОВО: https://$DOMAIN"
    echo "Откройте бота в Telegram и отправьте /start"
    exit 0
  fi
  sleep 3
done
stop "программа работает, но адрес https://$DOMAIN пока не открывается. Подождите 5 минут и запустите ещё раз."
