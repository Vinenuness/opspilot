FROM alpine:3.21

RUN apk add --no-cache openssh nginx curl procps coreutils bash sudo \
    && adduser -D -s /bin/sh opspilot \
    && mkdir -p /run/nginx /tmp/opspilot-cache \
    && chown -R opspilot:opspilot /tmp/opspilot-cache \
    && mkdir -p /etc/sudoers.d \
    && printf 'opspilot ALL=(root) NOPASSWD: /usr/local/sbin/opspilot-nginx-test "", /usr/local/sbin/opspilot-restart-nginx ""\n' > /etc/sudoers.d/opspilot \
    && chmod 0440 /etc/sudoers.d/opspilot \
    && ssh-keygen -A \
    && printf 'server {\n    listen 80;\n    server_name localhost;\n    location / { default_type text/plain; return 200 "OpsPilot target-server-01 healthy\\n"; }\n}\n' > /etc/nginx/http.d/default.conf

COPY entrypoint.sh /entrypoint.sh
COPY test-nginx.sh /usr/local/sbin/opspilot-nginx-test
COPY restart-nginx.sh /usr/local/sbin/opspilot-restart-nginx
RUN chmod 0755 /entrypoint.sh /usr/local/sbin/opspilot-nginx-test /usr/local/sbin/opspilot-restart-nginx
EXPOSE 22 80
ENTRYPOINT ["/entrypoint.sh"]
