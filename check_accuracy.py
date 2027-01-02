"""Compare my hand labels with the script's labels.

Half of the 200 messages were picked because the script found Urdu, half because
it did not, so results are weighted back to the real share of each kind.
Input: any filled-in private/hand_check*.csv, and private/labelled.csv
"""
from pathlib import Path

import pandas as pd

YES, NO = {"yes", "y"}, {"no", "n"}


def load_hand_labels():
    for path in sorted(Path("private").glob("hand_check*.csv")):
        d = pd.read_csv(path, encoding="utf-8-sig")
        answer = d.contains_urdu_yes_no.astype(str).str.strip().str.lower()
        if answer.isin(YES | NO).any():
            bad = d.row[~answer.isin(YES | NO)].tolist()
            if bad:
                print(f"Skipped {len(bad)} rows without a yes/no")
            d["mine"] = answer.isin(YES)
            return d[answer.isin(YES | NO)].set_index("row")
    raise SystemExit("No filled-in hand_check file found in private/")


hand = load_hand_labels()
df = pd.read_csv("private/labelled.csv")
hand["script"] = df.has_urdu.loc[hand.index]
pool = df[df[["n_ur", "n_en", "n_tr", "n_unknown"]].sum(axis=1) > 0]
share = pool.has_urdu.mean()                       # real share with Urdu, per the script

precision = hand[hand.script].mine.mean()          # script says Urdu: how often is it right?
missed = hand[~hand.script].mine.mean()            # script says no Urdu: how often is it wrong?
true_urdu = share * precision + (1 - share) * missed
print(f"Checked by hand: {len(hand)} messages")
print(f"Accuracy:  {100 * (share * precision + (1 - share) * (1 - missed)):.1f}%")
print(f"Precision: {100 * precision:.1f}%  (when the script says Urdu, it is right this often)")
print(f"Recall:    {100 * share * precision / true_urdu:.1f}%  (share of real Urdu messages it finds)")
wrong = hand[hand.script != hand.mine]
wrong[["message", "mine", "script"]].to_csv("private/mistakes.csv", encoding="utf-8-sig")
print(f"{len(wrong)} disagreements saved to private/mistakes.csv (private, do not share)")
