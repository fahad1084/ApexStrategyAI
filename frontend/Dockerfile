# ApexStrategy AI — web image (static build served by nginx).
#   docker build -t apexstrategy-web --build-arg VITE_API_BASE_URL=https://your-api/api/v1 frontend
# The API URL is fixed at build time (Vite inlines VITE_* variables).
FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ARG VITE_API_BASE_URL=http://localhost:8000/api/v1
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
RUN npm run build

FROM nginx:stable-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
