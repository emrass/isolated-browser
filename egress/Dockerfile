# Egress proxy for the isolated browser: squid that refuses private and
# link-local destinations, with an optional domain allowlist (EGRESS_MODE).
FROM ubuntu/squid:latest

COPY --chmod=0644 squid.conf /etc/squid/squid.conf
COPY --chmod=0644 allowed_domains.txt /etc/squid/allowed_domains.txt
COPY --chmod=0755 egress-entrypoint.sh /usr/local/bin/egress-entrypoint.sh

ENV EGRESS_MODE=observe
EXPOSE 3128
ENTRYPOINT ["egress-entrypoint.sh"]
CMD ["-f", "/etc/squid/squid.conf", "-NYC"]
