"""Provision the local TEKLIFOS demo workspace from environment variables."""

from __future__ import annotations

from sqlmodel import Session

from esnafos_backend.database import engine, migrate_database
from esnafos_backend.teklifos.demo_seed import seed_demo_workspace


def main() -> None:
    migrate_database()
    with Session(engine) as session:
        result = seed_demo_workspace(session)
    print(
        "TEKLIFOS demo hazır: "
        f"{result['email']} · {result['business_name']} · "
        f"{len(result['service_request_ids'])} senaryo"
    )


if __name__ == "__main__":
    main()
