FROM postgres:16.11-trixie@sha256:468e1f126ca5af849799cda06ac9b03d8090aae9fa5163408b3e8da44fad0702
RUN apt-get update \
 && apt-get install -y --no-install-recommends pgbackrest=2.55.1-1 \
 && rm -rf /var/lib/apt/lists/*
COPY backrest /usr/local/bin/infra-auth-pgbackrest
COPY pgbackrest.conf /etc/pgbackrest/pgbackrest.conf
COPY initialize.sh /docker-entrypoint-initdb.d/10-infra-auth.sh
