FROM local/breakwater-base:pinned
COPY --chmod=755 bin/ /usr/local/bin/
COPY --chown=1000:1000 home/ /home/sandbox/
COPY --chmod=755 home/ /opt/breakwater/home/
COPY --chmod=644 breakwater-refresh-home /opt/breakwater/refresh-home.py
COPY --chmod=755 breakwater-start /usr/local/bin/breakwater-start
