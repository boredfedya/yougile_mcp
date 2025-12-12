FROM python:3.11-slim

# # Устанавливаем прокси для apt
# RUN echo 'Acquire::http::Proxy "http://lebedevia:Python3.1@prox.mera.local:3128";' > /etc/apt/apt.conf.d/proxy.conf && \
#     echo 'Acquire::https::Proxy "http://lebedevia:Python3.1@prox.mera.local:3128";' >> /etc/apt/apt.conf.d/proxy.conf

# Устанавливаем переменные окружения для остальных инструментов
# ENV http_proxy=http://lebedevia:Python3.1@prox.mera.local:3128
# ENV https_proxy=http://lebedevia:Python3.1@prox.mera.local:3128
# ENV HTTP_PROXY=http://lebedevia:Python3.1@prox.mera.local:3128
# ENV HTTPS_PROXY=http://lebedevia:Python3.1@prox.mera.local:3128

# Для pip также установим прокси
#RUN pip config set global.proxy http://lebedevia:Python3.1@prox.mera.local:3128

WORKDIR /app
RUN pip install --upgrade pip
# Копируем requirements.txt и устанавливаем зависимости
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

EXPOSE 8000

CMD ["python", "main.py"]