# Build context is ./backend (see docker-compose.yml) so the shared audit-contract module is built from this checkout in the same Maven
# reactor; nothing depends on artifacts installed into a developer's local ~/.m2.
FROM maven:3.9.9-eclipse-temurin-21 AS build

WORKDIR /workspace
COPY pom.xml .
COPY audit-contract/pom.xml audit-contract/pom.xml
COPY audit-service/pom.xml audit-service/pom.xml
COPY identity-service/pom.xml identity-service/pom.xml
COPY ticketing-platform/pom.xml ticketing-platform/pom.xml
COPY audit-contract/src audit-contract/src
COPY ticketing-platform/src ticketing-platform/src
# Share downloads across backend builds; -U lets retries recheck cached transfer failures.
RUN --mount=type=cache,id=ticketing-backend-maven,target=/root/.m2,sharing=locked \
    set -eu; \
    for attempt in 1 2 3 4; do \
        if mvn -B -U -Dmaven.artifact.threads=1 -pl ticketing-platform -am -DskipTests package; then break; fi; \
        if [ "$attempt" -eq 4 ]; then exit 1; fi; \
        case "$attempt" in 1) delay=15 ;; 2) delay=30 ;; *) delay=60 ;; esac; \
        echo "Build failed (dependency download?); retrying in $delay seconds ($attempt/4)"; \
        sleep "$delay"; \
    done

FROM eclipse-temurin:21-jre-alpine

RUN apk add --no-cache curl
WORKDIR /app
COPY --from=build /workspace/ticketing-platform/target/*.jar app.jar

EXPOSE 8080
ENTRYPOINT ["java", "-jar", "app.jar"]
