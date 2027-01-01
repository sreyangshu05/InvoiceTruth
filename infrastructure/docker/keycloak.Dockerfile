# Build Keycloak once with the PostgreSQL driver and health support enabled.
FROM quay.io/keycloak/keycloak:26.8.4 AS builder

ENV KC_DB=postgres \
    KC_HEALTH_ENABLED=true \
    KC_CACHE=local

RUN /opt/keycloak/bin/kc.sh build

# Render terminates TLS and forwards HTTP to this container.
FROM quay.io/keycloak/keycloak:26.8.4

COPY --from=builder /opt/keycloak/ /opt/keycloak/

ENV KC_DB=postgres \
    KC_HEALTH_ENABLED=true \
    KC_CACHE=local \
    KC_HTTP_ENABLED=true \
    KC_HTTP_HOST=0.0.0.0 \
    KC_HTTP_PORT=10000 \
    KC_HOSTNAME_STRICT=true \
    KC_PROXY_HEADERS=xforwarded \
    JAVA_OPTS_KC_HEAP=-XX:MaxRAMPercentage=50

ENTRYPOINT ["/opt/keycloak/bin/kc.sh"]
CMD ["start", "--optimized"]
