def _record(bucket, gold, pred):
    if gold and pred:
        bucket["tp"] += 1
    elif not gold and pred:
        bucket["fp"] += 1
    elif gold and not pred:
        bucket["fn"] += 1
    else:
        bucket["tn"] += 1


def _precision(r):
    d = r["tp"] + r["fp"]
    return r["tp"] / d if d else 0.0


def _recall(r):
    d = r["tp"] + r["fn"]
    return r["tp"] / d if d else 0.0


def _f1(p, r):
    return 2 * p * r / (p + r) if (p + r) else 0.0