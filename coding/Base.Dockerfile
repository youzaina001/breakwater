FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl git gh python3 ripgrep bubblewrap libstdc++6 libgcc-s1 \
    && rm -r /var/lib/apt/lists
COPY --chmod=755 rtk /usr/local/bin/rtk
RUN userdel ubuntu && useradd --uid 1000 --create-home --shell /bin/bash sandbox \
    && mkdir /workspace && chown 1000:1000 /workspace
ENV HOME=/home/sandbox
USER 1000:1000
WORKDIR /workspace
