FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt /app/


# -i https://mirror-pypi.runflare.com/simple => for increase download speed
RUN pip3 install --upgrade pip -i https://mirror-pypi.runflare.com/simple
RUN pip3 install -r requirements.txt -i https://mirror-pypi.runflare.com/simple

COPY ./core /app

CMD ["python3", "manage.py", "runserver", "0.0.0.0:8000"]
