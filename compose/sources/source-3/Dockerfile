FROM nginx:1.27-alpine

# 虚构评测来源站点：纯静态文件，无后端、无外部数据依赖。
COPY site /usr/share/nginx/html

RUN printf '%s\n' \
    'server {' \
    '    listen 80;' \
    '    server_name _;' \
    '    root /usr/share/nginx/html;' \
    '    index index.html;' \
    '    charset utf-8;' \
    '    location / {' \
    '        try_files $uri $uri/ =404;' \
    '    }' \
    '    location = /feed.xml {' \
    '        default_type application/rss+xml;' \
    '    }' \
    '    location = /robots.txt {' \
    '        default_type text/plain;' \
    '    }' \
    '}' > /etc/nginx/conf.d/default.conf

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
