# Dry-run the AI team-split without needing the DB or HTTP server.
# Run from the repo root:
#   cd footbolski
#   python dry_run_split.py
import asyncio
import json
import os
import sys

# ---------------------------------------------------------------------------
# Bootstrap: point Python at the backend package and load env vars manually
# ---------------------------------------------------------------------------
BACKEND = os.path.join(os.path.dirname(__file__), "backend")
sys.path.insert(0, BACKEND)

# Parse backend/.env to get CLAUDE_API_KEY (and satisfy required settings)
_env_path = os.path.join(BACKEND, ".env")
_env = {}
with open(_env_path) as f:
    for line in f:
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, _, v = line.partition("=")
            _env[k.strip()] = v.strip()

os.environ.setdefault("DATABASE_URL", _env.get("DATABASE_URL", "postgresql+asyncpg://x:x@localhost/x"))
os.environ.setdefault("CLAUDE_API_KEY", _env.get("CLAUDE_API_KEY", ""))
os.environ.setdefault("MINIO_ENDPOINT", _env.get("MINIO_ENDPOINT", "localhost:9000"))
os.environ.setdefault("MINIO_ACCESS_KEY", _env.get("MINIO_ACCESS_KEY", "x"))
os.environ.setdefault("MINIO_SECRET_KEY", _env.get("MINIO_SECRET_KEY", "x"))

# ---------------------------------------------------------------------------
# Sample payload: fictional players in the shape the API sends to the agent.
# Players without a card get skill_rating=5 and notes="guest — no profile set".
# ---------------------------------------------------------------------------
PLAYERS = [
    # --- 9 players with full cards ---
    {"name": "Tomasz Keeper", "skill_rating": 7, "primary_position": "GK", "preferred_role": "Goalkeeper", "age": 34, "height_cm": 188, "build": "solid", "speed": 4, "technique": 5, "passing": 6, "defending": 6, "shooting": 3, "aerial": 8, "stamina": 6, "work_rate": 7, "notes": "Commands the box and organises the back line. Distribution is safe rather than quick.", "_composite_score": 5.62},
    {"name": "Marco Bianchi", "skill_rating": 7, "primary_position": "DEF", "preferred_role": "Centre-back", "age": 29, "height_cm": 183, "build": "athletic", "speed": 6, "technique": 5, "passing": 6, "defending": 8, "shooting": 4, "aerial": 8, "stamina": 7, "work_rate": 8, "notes": "Reads the game well and wins most headers. Prefers short, simple passes.", "_composite_score": 6.5},
    {"name": "Jonas Lind", "skill_rating": 6, "primary_position": "DEF", "preferred_role": "Full-back", "age": 31, "height_cm": 180, "build": "athletic", "speed": 7, "technique": 5, "passing": 5, "defending": 7, "shooting": 4, "aerial": 6, "stamina": 8, "work_rate": 8, "notes": "Gets up and down the flank all game. Crosses are hit and miss.", "_composite_score": 6.25},
    {"name": "Kofi Mensah", "skill_rating": 6, "primary_position": "DEF", "preferred_role": "Defensive", "age": 27, "height_cm": 178, "build": "slim", "speed": 8, "technique": 5, "passing": 5, "defending": 7, "shooting": 4, "aerial": 5, "stamina": 8, "work_rate": 7, "notes": "Quick recovery runs cover for teammates. Can switch off when the ball is far away.", "_composite_score": 6.12},
    {"name": "Pedro Alves", "skill_rating": 5, "primary_position": "DEF", "preferred_role": "Defensive", "age": 38, "height_cm": 176, "build": "stocky", "speed": 4, "technique": 5, "passing": 6, "defending": 7, "shooting": 5, "aerial": 6, "stamina": 5, "work_rate": 8, "notes": "Experienced and vocal. Positions himself well to make up for pace.", "_composite_score": 5.75},
    {"name": "Ivan Petrov", "skill_rating": 6, "primary_position": "DEF", "preferred_role": "Centre-back", "age": 33, "height_cm": 185, "build": "solid", "speed": 5, "technique": 4, "passing": 5, "defending": 7, "shooting": 5, "aerial": 7, "stamina": 6, "work_rate": 7, "notes": "Strong in the tackle and good in the air on set pieces.", "_composite_score": 5.75},
    {"name": "Lukas Weber", "skill_rating": 8, "primary_position": "MID", "preferred_role": "Box-to-box", "age": 28, "height_cm": 177, "build": "athletic", "speed": 7, "technique": 8, "passing": 8, "defending": 6, "shooting": 7, "aerial": 5, "stamina": 8, "work_rate": 9, "notes": "Links defence and attack. Rarely gives the ball away.", "_composite_score": 7.25},
    {"name": "Samir Haddad", "skill_rating": 7, "primary_position": "MID", "preferred_role": "Playmaker", "age": 25, "height_cm": 174, "build": "slim", "speed": 6, "technique": 8, "passing": 9, "defending": 4, "shooting": 6, "aerial": 4, "stamina": 7, "work_rate": 6, "notes": "Sees passes others don't. Needs a runner ahead of him to shine.", "_composite_score": 6.25},
    {"name": "Dan Novak", "skill_rating": 6, "primary_position": "MID", "preferred_role": "Central", "age": 30, "height_cm": 179, "build": "average", "speed": 5, "technique": 6, "passing": 7, "defending": 5, "shooting": 6, "aerial": 5, "stamina": 6, "work_rate": 7, "notes": "Reliable and tidy. Keeps the team's shape.", "_composite_score": 5.88},
    # --- 3 players with no card (AI gets name + skill 5 default) ---
    {"name": "Guest One", "skill_rating": 5, "notes": "guest — no profile set", "_composite_score": 5.0},
    {"name": "Guest Two", "skill_rating": 5, "notes": "guest — no profile set", "_composite_score": 5.0},
    {"name": "Guest Three", "skill_rating": 5, "notes": "guest — no profile set", "_composite_score": 5.0},
]


async def main() -> None:
    from app.agent.agent_router import _ai_split
    from app.core.config import get_settings

    settings = get_settings()
    if not settings.claude_api_key:
        print("ERROR: CLAUDE_API_KEY not found in backend/.env")
        sys.exit(1)

    print(f"Sending {len(PLAYERS)} players to Claude ({settings.claude_model})...\n")

    # Show what the AI actually receives
    print("=" * 60)
    print("PAYLOAD SENT TO AI:")
    print("=" * 60)
    for p in PLAYERS:
        has_card = "_composite_score" in p and p.get("notes") != "guest — no profile set"
        tag = "✓ card" if has_card else "✗ guest"
        print(f"  [{tag}] {p['name']:30s}  skill={p['skill_rating']}  composite={p['_composite_score']}")
    print()

    result = await _ai_split(PLAYERS, settings.claude_api_key, settings.claude_model)

    print("=" * 60)
    print("AI RESULT:")
    print("=" * 60)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
