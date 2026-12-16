FROM maven:3.10.2-eclipse-temurin-25-noble AS build
ARG SERVICE
WORKDIR /build
COPY . .
RUN --mount=type=cache,target=/root/.m2 mvn --batch-mode --quiet --projects ${SERVICE} --also-make package -DskipTests

FROM eclipse-temurin:25-jre-alpine
ARG SERVICE
WORKDIR /app
ADD --chmod=644 --checksum=sha256:da44154cea128257779c8a782b9651fd7c0c6aa177cd3810f9a867ac8509555d \
    https://repo1.maven.org/maven2/io/opentelemetry/javaagent/opentelemetry-javaagent/2.34.0/opentelemetry-javaagent-2.34.0.jar \
    opentelemetry-javaagent.jar
COPY --from=build /build/${SERVICE}/target/${SERVICE}-0.1.0.jar service.jar
USER nobody
ENV JAVA_TOOL_OPTIONS="-javaagent:/app/opentelemetry-javaagent.jar -XX:MaxRAMPercentage=60"
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
