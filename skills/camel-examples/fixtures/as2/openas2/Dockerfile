FROM eclipse-temurin:11-jre-jammy
RUN apt-get update && apt-get install -y --no-install-recommends unzip && rm -rf /var/lib/apt/lists/*
COPY OpenAS2Server-4.5.0.zip /tmp/openas2.zip
RUN mkdir -p /opt/openas2 && unzip -q /tmp/openas2.zip -d /opt/openas2 && rm /tmp/openas2.zip && chmod 755 /opt/openas2/bin/*.sh
WORKDIR /opt/openas2
ENV OPENAS2_BASE=/opt/openas2 OPENAS2_HOME=/opt/openas2
CMD ["/bin/sh", "-c", "cd /opt/openas2/bin && ./start-openas2.sh"]
