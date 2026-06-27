# 阶段一：高版本 Go 环境编译机器人
FROM golang:1.23 AS builder
RUN apt-get update && apt-get install -y git
WORKDIR /app
RUN git clone https://github.com/leqwq/telegram-dice-bot.git .
ENV CGO_ENABLED=0
RUN if [ -f go.mod ]; then go mod download; fi
RUN go build -o bot .

# 阶段二：轻量运行环境 + 注入 MariaDB 数据库 + Redis 缓存
FROM python:3.9-slim
# 安装 MariaDB 数据库和服务端，同时补上关键的 redis-server
RUN apt-get update && apt-get install -y mariadb-server mariadb-client redis-server && rm -rf /var/lib/apt/lists/*

WORKDIR /app
# 创建高权限的数据库目录，防止被 Hugging Face 的非 root 权限拦截
RUN mkdir -p /app/mysql_data && chmod -R 777 /app

COPY --from=builder /app/bot /app/bot

COPY --from=builder /app/internal/database/database.go /app/database.go
COPY start.py /app/start.py
RUN chmod +x /app/bot

EXPOSE 7860
CMD ["python", "start.py"]
