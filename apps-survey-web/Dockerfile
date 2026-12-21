FROM node:20-alpine AS build
WORKDIR /app
COPY package.json ./
# --ignore-scripts: kein Playwright-Download im Image (nur lokal für e2e)
RUN npm install --ignore-scripts
COPY . .
RUN npm run build

FROM nginx:alpine
RUN apk add --no-cache gettext
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY docker/entrypoint.sh /entrypoint.sh
RUN sed -i 's/\r$//' /entrypoint.sh && chmod +x /entrypoint.sh
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
ENTRYPOINT ["/entrypoint.sh"]
