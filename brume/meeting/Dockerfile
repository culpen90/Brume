FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS browser
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends firefox-esr ca-certificates xvfb xauth fonts-liberation fonts-noto-core pulseaudio pulseaudio-utils libopus0 python3 python3-aiohttp python3-pil python3-xlib && rm -rf /var/lib/apt/lists/*
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin brume
ENV HOME=/tmp/home XDG_RUNTIME_DIR=/tmp/xdg DISPLAY=:23
USER brume
WORKDIR /tmp

FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS onion
RUN apt-get update && apt-get install -y --no-install-recommends tor && rm -rf /var/lib/apt/lists/*
COPY torrc /etc/tor/torrc
COPY tor.sh /opt/tor.sh
USER 10001:10001
ENTRYPOINT ["/bin/sh", "/opt/tor.sh"]

FROM browser AS room
USER root
RUN apt-get update && apt-get install -y --no-install-recommends qrencode && rm -rf /var/lib/apt/lists/*
USER brume
COPY policies.json /usr/share/firefox-esr/distribution/policies.json
COPY --chown=root:root client /opt/brume/client
COPY gateway.py room.py desktop.py /opt/brume/
ENTRYPOINT ["python3", "-E", "-s", "-B", "-u", "/opt/brume/room.py"]

FROM browser AS tests
USER root
RUN apt-get update && apt-get install -y --no-install-recommends coturn libnss3-tools openssl && rm -rf /var/lib/apt/lists/*
COPY --from=room /usr/share/firefox-esr/distribution/policies.json /usr/share/firefox-esr/distribution/policies.json
COPY --from=room /opt/brume/ /opt/brume/
COPY tests/ /opt/brume/tests/
USER brume
WORKDIR /opt/brume
ENTRYPOINT ["python3", "-E", "-s", "-B", "-u", "-m", "unittest", "discover", "-v", "-s", "tests"]

FROM room AS release
