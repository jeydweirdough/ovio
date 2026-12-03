"""Make the sample accounts the sign-in page offers (services/demo_accounts.py), on this computer only.

    uv run python -m modules.platform.tools.demo_accounts [--company getmeds]

Run it again any time: it puts them right (role, apps, password) and adds what's missing. With the
backend running, the apps are told at once; otherwise each app makes the person at their first sign-in.
"""

import argparse
import sys

from modules.platform.config import get_settings
from modules.platform.data.db import make_engine, make_sessions
from modules.platform.data.migrate import upgrade
from modules.platform.data.models import Company
from modules.platform.services import demo_accounts
from sqlalchemy import select


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--company", default=demo_accounts.COMPANY, help="the company's short name (default: getmeds)")
    args = parser.parse_args()

    settings = get_settings()
    if not settings.demo_accounts_on:
        sys.exit("Sample accounts are for this computer only: they share a password the sign-in page shows. Not made.")
    engine = make_engine(settings.database_url)
    upgrade(engine)
    sessions = make_sessions(engine)
    with sessions() as db:
        said = demo_accounts.seed(db, args.company)
        db.commit()
        company_id = db.scalar(select(Company.id).where(Company.slug == args.company))
    for line in said or ["Every sample account was already there; put right."]:
        print(line)
    print(f"\nPassword for all of them: {demo_accounts.PASSWORD}  (sign-in page: the flask button beside the title)")

    # Tell the apps (roles, then the chart) so the people are there before their first sign-in.
    try:
        from modules.platform.links import org_push

        org_push.push_all(sessions, settings, company_id)
        print("The apps were told (if the backend is running; otherwise each app makes them at first sign-in).")
    except Exception as error:  # noqa: BLE001
        print(f"The apps weren't told now ({error}); each makes the person at their first sign-in.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
