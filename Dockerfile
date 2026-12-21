# SmartShuffle – bản web nhiều giáo viên
#   docker build -t smartshuffle .
#   docker run -p 8000:8000 -v smartshuffle-data:/data -e SS_PUBLIC_URL=https://de.truong.edu.vn smartshuffle
FROM python:3.12-slim

# LibreOffice (writer + math) để "In trực tiếp (PDF)" giữ được công thức; phông chữ tiếng Việt
RUN apt-get update \
 && apt-get install -y --no-install-recommends libreoffice-writer-nogui libreoffice-math-nogui \
      fonts-dejavu fonts-liberation fonts-noto-core libgl1 libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV SMARTSHUFFLE_MODE=web \
    SMARTSHUFFLE_DATA=/data \
    PYTHONUNBUFFERED=1 \
    PORT=8000
VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request,os;urllib.request.urlopen('http://127.0.0.1:%s/api/m/ping'%os.environ.get('PORT','8000'))"

CMD ["sh", "-c", "uvicorn app:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
