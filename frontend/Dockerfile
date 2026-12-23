FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
ARG VITE_COURSE_USER_ID
ENV VITE_COURSE_USER_ID=$VITE_COURSE_USER_ID
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]