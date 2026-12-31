#!/bin/bash
# Подключает помощника: проверяет ключ, сохраняет его и перезапускает программу.
set -uo pipefail
cd "$(dirname "$0")" || exit 1
[ -f .env ] || { echo "Сначала установите программу: bash install.sh"; exit 1; }
echo "Вставьте ключ OpenAI (sk-...) или Gemini и отправьте (на экране он не появится):"
KEY=
for _ in $(seq 8); do
  read -rs LINE || break
  KEY=$(printf %s "$LINE" | grep -oE '[A-Za-z0-9_.-]{30,}' | head -1)
  [ -n "$KEY" ] && break
  echo "Ключа не вижу. Вставьте ещё раз:"
done
[ -n "$KEY" ] || { echo "ОСТАНОВКА: ключ не получен."; exit 1; }
OLD=$(sed -n 's/^AI_KEY=//p' .env)
MODEL=$(sed -n 's/^AI_MODEL=//p' .env)
# Модель одного сервиса не подходит другому: при смене сервиса берём обычную
[ "${OLD:0:3}" = "${KEY:0:3}" ] || MODEL=
echo "Проверяю ключ..."
# Ключ передаётся через ввод, поэтому его не видно в списке процессов
if [[ $KEY == sk-* ]]; then
  NAME=OpenAI; SIGN='"output"'
  ANSWER=$(printf 'header = "Authorization: Bearer %s"\n' "$KEY" | curl -sS -m 60 -K - -H 'Content-Type: application/json' \
    -d "{\"model\":\"${MODEL:-gpt-6-luna}\",\"input\":\"Ответь одним словом: да\",\"store\":false}" https://api.openai.com/v1/responses 2>&1)
else
  NAME=Google; SIGN='"steps"'
  ANSWER=$(printf 'header = "x-goog-api-key: %s"\n' "$KEY" | curl -sS -m 60 -K - -H 'Content-Type: application/json' \
    -d "{\"model\":\"${MODEL:-gemini-3.8-flash}\",\"input\":\"Ответь одним словом: да\",\"store\":false}" https://generativelanguage.googleapis.com/v1beta/interactions 2>&1)
fi
if [[ $ANSWER != *"$SIGN"* ]]; then
  echo "$ANSWER" | sed -E 's/sk-[A-Za-z0-9_*-]+/(ключ скрыт)/g' | head -c 600; echo
  echo "ОСТАНОВКА: $NAME не принял запрос. Ключ не сохранён, программа работает как раньше."
  exit 1
fi
(umask 077; grep -vE '^AI_(KEY|MODEL)=' .env > .env.new; echo "AI_KEY=$KEY" >> .env.new; [ -z "$MODEL" ] || echo "AI_MODEL=$MODEL" >> .env.new; mv .env.new .env)
docker compose up -d && echo && echo "ГОТОВО: помощник подключён через $NAME. Отправьте боту голосовое."
