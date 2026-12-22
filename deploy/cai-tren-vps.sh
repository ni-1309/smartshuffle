#!/usr/bin/env bash
# Cài / cập nhật SmartShuffle trên VPS Ubuntu, nối sẵn với eCamLe chạy cùng máy (/opt/eduflow). Chạy bằng root:
#   curl -fsSL https://raw.githubusercontent.com/ni-1309/smartshuffle/main/deploy/cai-tren-vps.sh | bash -s TEN_MIEN [DIA_CHI_ECAMLE]
#   ví dụ: ... | bash -s xaode.edushieldcle.ap.vn https://eduflow.edushieldcle.ap.vn
# An toàn với các dự án khác trên cùng máy:
#   - Không dùng Docker (không đụng tường lửa), không nâng cấp Python/Node của hệ thống
#   - Chạy bằng người dùng riêng "smartshuffle", chỉ nghe ở 127.0.0.1, tự chọn cổng trống 8100-8199
#   - Chỉ thêm 1 cấu hình nginx riêng cho TEN_MIEN (kiểm tra nginx -t trước khi nạp lại)
#   - Với eCamLe: chỉ thêm 2 dòng SMARTSHUFFLE_* vào /opt/eduflow/.env (có bản sao, lỗi thì tự trả lại)
# Chạy lại lệnh này = cập nhật bản mới; dữ liệu (/var/lib/smartshuffle) và khóa chung được giữ nguyên.
set -euo pipefail
DOMAIN="${1:?Thieu ten mien, vi du: xaode.edushieldcle.ap.vn}"
ECAMLE_PUBLIC="${2:-https://eduflow.edushieldcle.ap.vn}"; ECAMLE_PUBLIC="${ECAMLE_PUBLIC%/}"
REPO_URL="${SS_REPO_URL:-https://github.com/ni-1309/smartshuffle.git}"
APP=/opt/smartshuffle
DATA=/var/lib/smartshuffle
ENVF=/etc/smartshuffle.env
EDU_ENV=/opt/eduflow/.env
[ "$(id -u)" -eq 0 ] || { echo "Hay chay bang root."; exit 1; }
[[ "$DOMAIN" =~ ^[a-z0-9.-]+$ ]] || { echo "Ten mien khong hop le: $DOMAIN"; exit 1; }

echo "=== 1/6 Goi he thong can thiet ==="
export DEBIAN_FRONTEND=noninteractive
apt-get update -y -q
apt-get install -y -q git python3 python3-venv python3-pip libgl1 libglib2.0-0 fonts-dejavu fonts-liberation curl openssl
# LibreOffice: de "In truc tiep (PDF)" giu duoc cong thuc. Khong co cung van chay (tai Word van binh thuong).
apt-get install -y -q --no-install-recommends libreoffice-writer-nogui libreoffice-math-nogui \
  || apt-get install -y -q --no-install-recommends libreoffice-writer libreoffice-math \
  || echo "!! Khong cai duoc LibreOffice – bo qua (chi mat chuc nang in PDF truc tiep)."
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' \
  || { echo "Can Python >= 3.10 (may dang co $(python3 -V)). Dung cai dat."; exit 1; }

echo "=== 2/6 Ma nguon SmartShuffle ==="
id smartshuffle >/dev/null 2>&1 || useradd --system --home "$DATA" --shell /usr/sbin/nologin smartshuffle
mkdir -p "$DATA"; chown smartshuffle:smartshuffle "$DATA"; chmod 750 "$DATA"
if [ -d "$APP/.git" ]; then git -C "$APP" fetch -q --depth 1 origin main && git -C "$APP" reset -q --hard origin/main
else rm -rf "$APP"; git clone -q --depth 1 "$REPO_URL" "$APP"; fi
[ -x "$APP/.venv/bin/python" ] || python3 -m venv "$APP/.venv"
sed '/chỉ cần cho kiểm thử/,$d' "$APP/requirements.txt" > "$APP/.req-server.txt"
"$APP/.venv/bin/pip" install -q --upgrade pip
"$APP/.venv/bin/pip" install -q -r "$APP/.req-server.txt"

echo "=== 3/6 Cau hinh ==="
port_free() { ! ss -ltnH "( sport = :$1 )" 2>/dev/null | grep -q .; }
get() { grep -E "^$1=" "$2" 2>/dev/null | tail -1 | cut -d= -f2- || true; }
PORT="$(get SS_PORT "$ENVF")"
if [ -z "$PORT" ]; then for p in $(seq 8100 8199); do if port_free "$p"; then PORT="$p"; break; fi; done; fi
[ -n "$PORT" ] || { echo "Khong tim duoc cong trong 8100-8199."; exit 1; }
# Khóa chung: ưu tiên khóa eCamLe đang dùng, rồi khóa SmartShuffle đã có, nếu chưa có thì tạo mới
SECRET="$(get SMARTSHUFFLE_SECRET "$EDU_ENV")"; [ ${#SECRET} -ge 32 ] || SECRET="$(get SS_ECAMLE_SECRET "$ENVF")"
[ ${#SECRET} -ge 32 ] || SECRET="$(openssl rand -hex 32)"
EDU_PORT="$(get PORT "$EDU_ENV")"
SCHOOL="$(get SS_SCHOOL_NAME "$ENVF")"; SCHOOL="${SCHOOL:-Trường THPT Cẩm Lệ}"
REG="$(get SS_REGISTRATION "$ENVF")"; REG="${REG:-closed}"
umask 027
cat > "$ENVF.new" <<EOT
# Cấu hình SmartShuffle – tạo bởi deploy/cai-tren-vps.sh (giữ bí mật, không đưa lên GitHub)
SS_PORT=$PORT
SMARTSHUFFLE_MODE=web
SMARTSHUFFLE_DATA=$DATA
HOME=$DATA
PYTHONUNBUFFERED=1
SS_PUBLIC_URL=https://$DOMAIN
SS_SCHOOL_NAME=$SCHOOL
# closed: giáo viên chỉ vào qua eCamLe (mục Xáo đề – Chấm bài), không tự đăng ký
SS_REGISTRATION=$REG
SS_ECAMLE_URL=$ECAMLE_PUBLIC
SS_ECAMLE_API_URL=${EDU_PORT:+http://127.0.0.1:$EDU_PORT}
SS_ECAMLE_SECRET=$SECRET
EOT
[ -n "$EDU_PORT" ] || sed -i '/^SS_ECAMLE_API_URL=$/d' "$ENVF.new"
chown root:smartshuffle "$ENVF.new"; chmod 640 "$ENVF.new"; mv "$ENVF.new" "$ENVF"
umask 022

echo "=== 4/6 Dich vu he thong (cong noi bo $PORT) ==="
cat > /etc/systemd/system/smartshuffle.service <<EOT
[Unit]
Description=SmartShuffle - Xao de, cham trac nghiem
After=network.target

[Service]
User=smartshuffle
Group=smartshuffle
WorkingDirectory=$APP
EnvironmentFile=$ENVF
ExecStart=$APP/.venv/bin/uvicorn app:app --host 127.0.0.1 --port $PORT --proxy-headers --forwarded-allow-ips=127.0.0.1
Restart=always
RestartSec=3
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
ReadWritePaths=$DATA

[Install]
WantedBy=multi-user.target
EOT
systemctl daemon-reload
systemctl enable -q smartshuffle
systemctl restart smartshuffle
for i in $(seq 1 30); do curl -fs "http://127.0.0.1:$PORT/api/m/ping" >/dev/null && break; sleep 1; done
curl -fs "http://127.0.0.1:$PORT/api/m/ping" >/dev/null || { echo "SmartShuffle khong khoi dong duoc. Xem: journalctl -u smartshuffle -n 50"; exit 1; }
echo ">> SmartShuffle dang chay."

echo "=== 5/6 nginx + HTTPS cho $DOMAIN ==="
SITE=/etc/nginx/sites-available/smartshuffle
if [ -d /etc/nginx/sites-available ]; then
  cat > "$SITE.new" <<EOT
# SmartShuffle – tạo bởi deploy/cai-tren-vps.sh
server {
    listen 80;
    listen [::]:80;
    server_name $DOMAIN;
    client_max_body_size 30m;
    location / {
        proxy_pass http://127.0.0.1:$PORT;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 300s;
    }
}
EOT
  if [ -f "$SITE" ] && grep -q "listen 443" "$SITE"; then
    # Đã có HTTPS từ lần cài trước: chỉ cập nhật cổng
    sed -i "s#proxy_pass http://127.0.0.1:[0-9]*;#proxy_pass http://127.0.0.1:$PORT;#" "$SITE"; rm -f "$SITE.new"
  else
    mv "$SITE.new" "$SITE"
  fi
  ln -sf "$SITE" /etc/nginx/sites-enabled/smartshuffle
  if nginx -t 2>/dev/null; then systemctl reload nginx
  else rm -f /etc/nginx/sites-enabled/smartshuffle; nginx -t; echo "Cau hinh nginx loi – da go cau hinh SmartShuffle, nginx giu nguyen."; exit 1; fi
  if [ -n "$(getent ahostsv4 "$DOMAIN" | awk 'NR==1{print $1}')" ]; then
    command -v certbot >/dev/null || apt-get install -y -q certbot python3-certbot-nginx
    certbot --nginx -d "$DOMAIN" --redirect --keep-until-expiring -n 2>/dev/null \
      || certbot --nginx -d "$DOMAIN" --redirect --keep-until-expiring \
      || echo "!! Chua bat duoc HTTPS. Chay lai sau: certbot --nginx -d $DOMAIN --redirect"
  else
    echo "!! $DOMAIN chua tro ve may chu (chua co ban ghi DNS). Them ban ghi A roi chay lai lenh cai nay."
  fi
else
  echo "!! Khong thay nginx – bo qua (SmartShuffle chi chay o 127.0.0.1:$PORT)."
fi

echo "=== 6/6 Noi voi eCamLe ==="
if [ -f "$EDU_ENV" ]; then
  if [ "$(get SMARTSHUFFLE_SECRET "$EDU_ENV")" = "$SECRET" ] && [ "$(get SMARTSHUFFLE_URL "$EDU_ENV")" = "https://$DOMAIN" ]; then
    echo ">> eCamLe da noi san, khong can sua."
  else
    cp -p "$EDU_ENV" "$EDU_ENV.truoc-smartshuffle"
    TMP="$(mktemp /opt/eduflow/.env.XXXXXX)"
    grep -vE '^SMARTSHUFFLE_(URL|SECRET)=' "$EDU_ENV" > "$TMP" || true
    printf 'SMARTSHUFFLE_URL=https://%s\nSMARTSHUFFLE_SECRET=%s\n' "$DOMAIN" "$SECRET" >> "$TMP"
    chown --reference="$EDU_ENV" "$TMP"; chmod --reference="$EDU_ENV" "$TMP"; mv "$TMP" "$EDU_ENV"
    systemctl restart eduflow; sleep 3
    if systemctl is-active -q eduflow; then echo ">> Da bat lien ket trong eCamLe."
    else cp -p "$EDU_ENV.truoc-smartshuffle" "$EDU_ENV"; systemctl restart eduflow
         echo "!! eCamLe khong khoi dong lai duoc – da tra cau hinh cu. Kiem tra: journalctl -u eduflow -n 50"; exit 1; fi
  fi
  [ -f /opt/eduflow/server/smartshuffle.js ] || echo "!! eCamLe tren may chu la ban cu (chua co server/smartshuffle.js): hay cap nhat eCamLe thi muc 'Xao de – Cham bai' moi hien."
else
  echo "!! Khong thay $EDU_ENV – bo qua buoc noi eCamLe."
fi
echo
echo "================================================"
echo " XONG. SmartShuffle: https://$DOMAIN"
echo " Giao vien vao eCamLe -> muc 'Xao de – Cham bai'."
echo " Nhat ky: journalctl -u smartshuffle -f"
echo "================================================"
