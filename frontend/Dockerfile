FROM nginx:1.27-alpine

# Substituted into the Nginx template when the container starts (envsubst).
ENV BACKEND_HOST=backend \
    BACKEND_PORT=5000

COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY public/ /usr/share/nginx/html/

EXPOSE 80
