FROM python:3.11-slim

WORKDIR /app
RUN pip install --upgrade pip
# Копируем requirements.txt и устанавливаем зависимости
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

EXPOSE 8000

CMD ["python", "main.py"]