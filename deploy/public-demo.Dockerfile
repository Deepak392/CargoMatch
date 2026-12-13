FROM cargomatch-frontend:latest
ENV NEXT_PUBLIC_API_URL=/ NEXT_PUBLIC_PUBLIC_DEMO=1 NEXT_PUBLIC_GOOGLE_MAPS_API_KEY="" NEXT_PUBLIC_GOOGLE_MAPS_MAP_ID=""
COPY --chown=node:node app ./app
COPY --chown=node:node components ./components
COPY --chown=node:node lib ./lib
RUN npm run build
