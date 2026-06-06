#!/usr/bin/env python3
import sys
import argparse

from gql import Client, gql
from gql.transport.aiohttp import AIOHTTPTransport
from datetime import datetime, timedelta, timezone

transport = AIOHTTPTransport(url="https://sources.letsemploy.org/graphql")

client = Client(transport=transport)

parser = argparse.ArgumentParser(
    prog="check_healthy_ojobpub",
    description="Check the health status of a source in Let's Employ! based on its domain.",
)

parser.add_argument(
    "domain",
    type=str,
    help="The domain of the source to check (e.g., 'example.com').",
)

# Provide a GraphQL query
query = gql("""
query source {
  source(domain: "%(domain)s") {
    id
    nextVisitAt
    lastVisitedAt
    domain
    jobsCount
    lastStatusChangedAt
    status
    probes(size: 1) {
      items {
        createdAt
        checks {
          items {
            details
            status
            checkKey
          }
        }
      }
    }
  }
}
""" % {"domain": parser.parse_args().domain})

# Execute the query on the transport
result = client.execute(query)

if not result["source"]:
    print(f"CRITICAL, no source found for domain {parser.parse_args().domain}.")
    sys.exit(2)

if result["source"]["status"] == "PENDING":
    print(f"UNKNOWN, status is pending.")
    sys.exit(3)

elif result["source"]["status"] == "HEALTHY":
    print(
        f"OK, last visited at {result['source']['lastVisitedAt']}, healthy since {result['source']['lastStatusChangedAt']}."
    )
    sys.exit(0)

else:
    last_status_changed_at = result["source"]["lastStatusChangedAt"]

    severity = "WARNING"
    exit_code = 1

    if last_status_changed_at:
        # GraphQL timestamps usually end with Z, normalize to a UTC offset for parsing.
        parsed_last_status_changed_at = datetime.fromisoformat(
            last_status_changed_at.replace("Z", "+00:00")
        )
        now = datetime.now(timezone.utc)

        if now - parsed_last_status_changed_at > timedelta(days=5):
            severity = "CRITICAL"
            exit_code = 2

    print(
        f"{severity}, last visited at {result['source']['lastVisitedAt']}, unhealthy since {result['source']['lastStatusChangedAt']}."
    )
    sys.exit(exit_code)
