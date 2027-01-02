#!/bin/bash
# Обновление по кнопке из приложения. Запускает служба arenda-update, когда программа оставляет файл control/in/request.
# Файл только сигнал: его содержимое не читается, версия всегда берётся из основной ветки GitHub.
set -uo pipefail
main() {
  cd "$(dirname "$0")" || exit 1
  exec 9>/run/lock/arenda-update.lock; flock -n 9 || exit 0
  rm -f control/in/request
  report() { printf '{"state":"%s","why":"%s","at":%s}\n' "$1" "${2:-}" "$(date +%s)" > control/out/status.tmp && mv control/out/status.tmp control/out/status.json; }
  report running
  echo "=== $(date '+%F %T')"
  git fetch -q origin main && git merge -q --ff-only origin/main || { report failed git; exit 1; }
  # Копия базы до обновления: если новая версия окажется плохой, будет к чему вернуться
  if docker compose exec -T db pg_dump -U arenda -Fc arenda > backups/.before.tmp; then mv backups/.before.tmp backups/before-update.dump
  else rm -f backups/.before.tmp; report failed backup; exit 1; fi
  if bash install.sh < /dev/null; then report done; else report failed install; exit 1; fi
  docker image prune -f --filter label=com.docker.compose.project=arenda > /dev/null
  rm -f control/in/request
  exit 0
}
main "$@"
