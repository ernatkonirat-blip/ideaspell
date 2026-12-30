#!/usr/bin/env bash
# IdeaSpell-ді Ubuntu серверіне орнату және жаңарту. Қайта іске қосса, жаңа нұсқасын алады, деректер сақталады.
#   curl -fsSL https://raw.githubusercontent.com/ernatkonirat-blip/ideaspell/main/deploy/install.sh | bash
set -euo pipefail

DOMAIN="${IDEASPELL_DOMAIN:-ideaspell.mindrelay.tech}"
REPO="${IDEASPELL_REPO:-https://github.com/ernatkonirat-blip/ideaspell.git}"
ROOT=/opt/ideaspell
SITE=/etc/nginx/sites-available/ideaspell
say() { printf '\n== %s\n' "$*"; }
die() { printf '\nҚАТЕ: %s\n' "$*" >&2; exit 1; }

main() {
  [ "$(id -u)" = 0 ] || die "root ретінде іске қосыңыз"
  command -v nginx >/dev/null || die "nginx табылмады"

  say "1/6 Керек бағдарламалар"
  if ! command -v git >/dev/null || ! python3 -c 'import ensurepip' 2>/dev/null; then
    apt-get update -qq && apt-get install -y -qq git python3-venv
  fi
  id ideaspell >/dev/null 2>&1 || useradd --system --home-dir "$ROOT" --shell /usr/sbin/nologin ideaspell

  say "2/6 Код"
  mkdir -p "$ROOT/data" "$ROOT/backups"
  if [ -d "$ROOT/app/.git" ]; then git -C "$ROOT/app" fetch -q origin main && git -C "$ROOT/app" reset -q --hard origin/main
  else git clone -q "$REPO" "$ROOT/app"; fi
  if [ -f "$ROOT/data/db.sqlite3" ]; then
    B="$ROOT/backups/db_$(date +%Y%m%d_%H%M%S).sqlite3"
    python3 -c 'import sqlite3,sys; a,b=map(sqlite3.connect,sys.argv[1:]); a.backup(b)' "$ROOT/data/db.sqlite3" "$B"
    chmod 600 "$B"; echo "Дерекқор көшірмесі: $B"
  fi
  [ -x "$ROOT/venv/bin/python" ] || python3 -m venv "$ROOT/venv"
  "$ROOT/venv/bin/pip" install -q --disable-pip-version-check -r "$ROOT/app/requirements.txt" 'gunicorn>=23,<24'

  say "3/6 Дерекқор мен статика"
  cat > "$ROOT/env" <<EOF
IDEASPELL_DEBUG=0
IDEASPELL_HOSTS=$DOMAIN
IDEASPELL_DATA=$ROOT/data
EOF
  mkdir -p "$ROOT/data/media"
  chown -R ideaspell:www-data "$ROOT/data"; chmod 750 "$ROOT/data"; chmod 700 "$ROOT/backups"
  set -a; . "$ROOT/env"; set +a
  cd "$ROOT/app"
  as_app() { runuser -u ideaspell -g www-data -- env IDEASPELL_DEBUG=0 IDEASPELL_HOSTS="$DOMAIN" IDEASPELL_DATA="$ROOT/data" "$ROOT/venv/bin/python" manage.py "$@"; }
  as_app migrate -v0
  as_app seed_ideas
  chmod 600 "$ROOT/data/.secret_key" "$ROOT/data/db.sqlite3"
  "$ROOT/venv/bin/python" manage.py collectstatic --noinput -v0

  say "4/6 Қызмет"
  cat > /etc/systemd/system/ideaspell.service <<EOF
[Unit]
Description=IdeaSpell
After=network.target

[Service]
User=ideaspell
Group=www-data
UMask=0007
WorkingDirectory=$ROOT/app
EnvironmentFile=$ROOT/env
RuntimeDirectory=ideaspell
RuntimeDirectoryMode=0750
ExecStart=$ROOT/venv/bin/gunicorn --workers 2 --threads 4 --timeout 60 --bind unix:/run/ideaspell/web.sock ideaspell_project.wsgi
Restart=always
RestartSec=3
MemoryMax=500M
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=$ROOT/data

[Install]
WantedBy=multi-user.target
EOF
  systemctl daemon-reload
  systemctl enable -q ideaspell
  systemctl restart ideaspell

  say "5/6 nginx және HTTPS"
  if [ ! -f "$SITE" ]; then
    cat > "$SITE" <<EOF
limit_req_zone \$binary_remote_addr zone=ideaspell_auth:1m rate=20r/m;

server {
    listen 80;
    server_name $DOMAIN;
    client_max_body_size 15m;
    add_header X-Content-Type-Options nosniff always;

    location /static/ { alias $ROOT/app/staticfiles/; expires 7d; }
    location /media/idea_attachments/ {
        alias $ROOT/data/media/idea_attachments/;
        add_header X-Content-Type-Options nosniff always;
        add_header Content-Disposition attachment always;
    }
    location /media/ideas/ { alias $ROOT/data/media/ideas/; }

    location ~ ^/(login|register|admin/login)/ {
        limit_req zone=ideaspell_auth burst=10 nodelay;
        proxy_pass http://unix:/run/ideaspell/web.sock;
        include /etc/nginx/proxy_params;
    }
    location / {
        proxy_pass http://unix:/run/ideaspell/web.sock;
        include /etc/nginx/proxy_params;
    }
}
EOF
    ln -sf "$SITE" /etc/nginx/sites-enabled/ideaspell
    if ! nginx -t 2>/tmp/ideaspell_nginx.log; then
      rm -f /etc/nginx/sites-enabled/ideaspell "$SITE"
      cat /tmp/ideaspell_nginx.log; die "nginx баптауы өтпеді. Қайтарып алдым, басқа сайттарға әсер еткен жоқ."
    fi
    systemctl reload nginx
  fi
  if ! grep -q ssl_certificate "$SITE"; then
    command -v certbot >/dev/null || die "certbot табылмады"
    certbot --nginx -d "$DOMAIN" --redirect --non-interactive || die "Сертификат алынбады. Жоғарыдағы жазуды жіберіңіз."
  fi

  say "6/6 Тексеру"
  for _ in $(seq 15); do
    CODE=$(curl -s -o /dev/null -w '%{http_code}' "https://$DOMAIN/" || true)
    [ "$CODE" = 200 ] && break; sleep 2
  done
  if [ "$CODE" != 200 ]; then
    systemctl --no-pager -n 25 status ideaspell || true
    die "Сайт $CODE қайтарды. Жоғарыдағы жазуды жіберіңіз."
  fi
  echo "Сайт жұмыс істеп тұр: https://$DOMAIN"
  if [ -f /opt/portfolio/data/resume.json ]; then python3 "$ROOT/app/deploy/portfolio_card.py" "https://$DOMAIN" || echo "Портфолио жаңармады"; fi
}

main
