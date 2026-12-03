FROM python:3.11

WORKDIR /code

COPY ./requirements.txt /code/requirements.txt

RUN pip install --no-cache-dir --upgrade -r /code/requirements.txt

COPY ./app /code/app

# Add the uploads folder and give the user within the docker environment permission to access, modify and add things
RUN mkdir -p /code/app/uploads && chmod -R 777 /code/app/uploads

# This can be overridden in .env if declared in docker-compose
ENV MODE=production

EXPOSE 8080

# Plain HTTP on 8080, TLS is terminated by the hosting provider.
# Set MODE=development in .env when run locally to reload on code changes.
CMD ["sh", "-c", "if [ \"$MODE\" = 'development' ]; then uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload; else uvicorn app.main:app --host 0.0.0.0 --port 8080 --proxy-headers --forwarded-allow-ips='*'; fi"]
