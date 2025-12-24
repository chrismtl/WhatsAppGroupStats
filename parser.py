import re
import pandas as pd
from variables import aliases

# ========= STEP 1 — Load raw text =========
with open("_chat.txt", "r", encoding="utf-8") as f:
    lines = f.readlines()

# ========= STEP 2 — Remove ALL directional / invisible chars =========
INVISIBLE = r'[\u200E\u200F\u202A-\u202E\u2066-\u2069]'
def clean_invisible(s):
    return re.sub(INVISIBLE, '', s)

lines = [clean_invisible(line.rstrip("\n")) for line in lines]

# ========= STEP 3 — Detect start of a message =========
# Matches: [dd.mm.yy HH:MM:SS] any text
msg_start = re.compile(r'^\[(\d{2}\.\d{2}\.\d{2}) (\d{2}:\d{2}:\d{2})\]\s*(.*)$')

entries = []
current = {"date": None, "time": None, "user": None, "message": ""}

def finalize():
    if current["date"] is not None:
        entries.append(current.copy())

for raw in lines:

    m = msg_start.match(raw)
    if m:
        # Save previous
        finalize()

        date, time, rest = m.groups()

        # ==========================
        # Possible formats for rest:
        # "user: text"
        # "~ user: text"
        # "user" (system message)
        # ==========================

        # Remove leading "~ " if present
        if rest.startswith("~ "):
            rest = rest[2:].strip()

        # Split name and message
        if ":" in rest:
            user, msg = rest.split(":", 1)
            user = user.strip()
            msg = msg.strip()
        else:
            # System message (no colon)
            user = None
            msg = rest.strip()

        current = {
            "date": date,
            "time": time,
            "user": user,
            "message": msg
        }

    else:
        # Continuation of previous message (multiline)
        current["message"] += "\n" + raw

# Add final
finalize()

# ========= STEP 4 — Create DataFrame =========
df = pd.DataFrame(entries)
df["datetime"] = pd.to_datetime(df["date"] + " " + df["time"],
                                format="%d.%m.%y %H:%M:%S",
                                errors="coerce")

df = df[["datetime", "user", "message"]]


# ========= STEP 5 — Remove Aliases =========
def normalize_users(df, aliases):
    """
    df: DataFrame with a 'user' column (already cleaned)
    aliases: dict {canonical_name: [list_of_aliases]}
    Returns: DataFrame with normalized user names.
    """

    # Build alias → canonical map
    alias_map = {}
    for canonical, alts in aliases.items():
        alias_map[canonical] = canonical
        for alt in alts:
            alias_map[alt] = canonical

    # Normalize user column
    def normalize(u):
        if u is None:
            return None
        return alias_map.get(u.strip(), u)

    df = df.copy()
    df["user"] = df["user"].apply(normalize)
    return df

df = normalize_users(df, aliases)

# ========= STEP 6 — Remove System =========
df = df[df["user"] != "System"]

# ========= STEP 7 — Export DataFrame =========
df.to_parquet("_chat_clean.parquet", index=False)

