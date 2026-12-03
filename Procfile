web: flask --app app init-db && gunicorn -k gevent -w 1 --timeout 120 --graceful-timeout 30 --bind 0.0.0.0:$PORT app:app
