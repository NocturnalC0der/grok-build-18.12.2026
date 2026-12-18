def euros(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return ""
    e, c = int(v), round((v - int(v)) * 100)
    return f"{e} euros" + (f" {c:02d}" if c else "")


def hhmm(iso):
    s = str(iso or "")
    return s[11:16] if len(s) >= 16 else s


def who(p):
    if not p:
        return ""
    a = int(p.get("adults") or 1)
    kids = len(p.get("children_ages") or [])
    parts = [f"{a} adult" + ("s" if a != 1 else "")] + ([f"{kids} child" + ("ren" if kids != 1 else "")] if kids else [])
    return " for " + " and ".join(parts)
