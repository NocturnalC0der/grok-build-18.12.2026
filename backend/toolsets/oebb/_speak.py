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
