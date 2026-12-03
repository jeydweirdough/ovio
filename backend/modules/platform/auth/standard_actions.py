"""The standard actions every role is described in (2026-11-04), whatever app and area it is for.

CRUD:      create, read, update, delete
Workflow:  submit, approve, reject, return, cancel, reopen
Special:   import, export, print, assign, transfer, post, void
Other:     anything an app offers that isn't one of these (receive, dispatch, release, verify...): kept as the app names it.

Each app keeps declaring and enforcing its own permissions ("customers.edit"); this only names them the same way, so a
role is read, compared and set in one vocabulary, and the defaults of each corporate level are written once.
Nothing here grants anything by itself: a standard action is only what an app's own action word means.
"""

CRUD = ("create", "read", "update", "delete")
WORKFLOW = ("submit", "approve", "reject", "return", "cancel", "reopen")
SPECIAL = ("import", "export", "print", "assign", "transfer", "post", "void")
STANDARD = CRUD + WORKFLOW + SPECIAL

# What an app's own action word means. Only words with one clear meaning: the rest stay "other", never guessed.
WORDS = {"view": "read", "edit": "update", **{a: a for a in STANDARD if a not in ("read", "update")}}

# What a role may do by default, by corporate level (2026-12-04: corporate roles are the default; the Pharma
# preset's Coachee, Coach and Mentor are the same levels by other names). Delete, post and void are never default.
STAFF = ("read", "create", "update", "submit", "print")
SUPERVISOR = STAFF + ("approve", "reject", "return", "assign", "export")
DEPARTMENT_HEAD = SUPERVISOR + ("import", "cancel", "reopen", "transfer")
GENERAL_MANAGER = DEPARTMENT_HEAD
LEVELS = {"staff": STAFF, "supervisor": SUPERVISOR, "department_head": DEPARTMENT_HEAD, "general_manager": GENERAL_MANAGER}
# Whose records each level reaches, in the order a module's scopes are tried.
REACH = {"staff": ("own",), "supervisor": ("team", "managed", "own"), "department_head": ("managed", "team", "own"),
         "general_manager": ("all", "managed", "team", "own")}
# The Pharma preset's names for the same levels (Getmeds' Mentor, Coach, Coachee).
ALIASES = {"coachee": "staff", "coach": "supervisor", "mentor": "department_head"}
for _alias, _level in ALIASES.items():
    LEVELS[_alias], REACH[_alias] = LEVELS[_level], REACH[_level]
# Mentor, Coach and Coachee reached people below them (managed) before their team, as before.
REACH["coach"] = ("managed", "team", "own")


def standard_of(action_key: str) -> str | None:
    """The standard action an app's action word means, or None for an "other" action."""
    return WORDS.get(str(action_key).strip().lower())


def kind_of(standard: str | None) -> str:
    return "crud" if standard in CRUD else "workflow" if standard in WORKFLOW else "special" if standard in SPECIAL else "other"


def describe(areas: list[dict]) -> list[dict]:
    """The module's areas, each action carrying its standard action and kind."""
    out = []
    for area in areas:
        actions = []
        for a in area.get("actions", []):
            std = standard_of(a.get("key", ""))
            actions.append({**a, "standard": std, "kind": kind_of(std)})
        out.append({**area, "actions": actions})
    return out


def defaults(areas: list[dict], scopes: list[dict], level: str) -> tuple[list[str], str | None]:
    """The permissions a level holds by default in one module, and the reach it gets there (None: the module has none)."""
    allowed = set(LEVELS[level])
    held = sorted({a["permission"] for area in areas for a in area.get("actions", []) if standard_of(a.get("key", "")) in allowed})
    offered = {s.get("key") for s in scopes}
    reach = next((r for r in REACH[level] if r in offered), None)
    return held, reach
