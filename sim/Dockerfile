# Same Debian release and evdev package as Raspberry Pi OS Trixie on the Pi.
FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-evdev \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /relay
COPY hidrelay.py /relay/
COPY sim/ /relay/sim/
ENTRYPOINT ["python3", "-u"]
CMD ["sim/test_relay.py"]
