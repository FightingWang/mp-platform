
FROM --platform=$BUILDPLATFORM ghcr.io/rachelos/base-full:latest as werss-base

FROM node:20-alpine AS frontend-build
WORKDIR /ui
COPY web_ui/package*.json ./
RUN npm install
COPY web_ui/ ./
RUN npm run build

FROM werss-base
ENV PIP_INDEX_URL=https://pypi.org/simple
# ENV PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple

WORKDIR /app
COPY requirements.txt .
RUN python3 -m pip install --no-cache-dir -r requirements.txt
RUN python3 -m playwright install chromium
RUN echo "1.0.$(date +%Y%m%d.%H%M)">>docker_version.txt
COPY . .
COPY --from=frontend-build /ui/dist/ /app/static/
RUN rm -f install.sh start.sh \
    && cp config.example.yaml config.yaml \
    && sed -i 's/\r$//' script/start.sh script/deploy.sh \
    && chmod +x script/start.sh script/deploy.sh
EXPOSE 8001
CMD ["bash", "script/deploy.sh", "container-start"]
