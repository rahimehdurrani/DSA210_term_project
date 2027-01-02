"""Label every word as Roman Urdu (ur), English (en), Turkish (tr) or unknown.

How a word is labelled, in order:
  1. Names of group members are skipped.
  2. Words in my Roman Urdu or Turkish lists get that label.
  3. Words that exist in both Urdu and English ("to", "is", "us") take the
     language of the clear words around them, and default to English.
  4. Common English words (wordfreq package) and chat slang are English.
  5. Anything left is unknown.

Needs:  pip install wordfreq pandas
Input:  private/messages.csv, private/sender_key.csv
Output: private/labelled.csv    one row per message with word counts by language
        private/hand_check.csv  200 messages to label by hand, only with:
                                python label_words.py --hand-check
"""
import re
import sys
from collections import Counter
from pathlib import Path

import pandas as pd
from wordfreq import zipf_frequency

URDU = set("""
yar yaar yr yaara abay abey abe bhai bhae bhaii bhayya behen baji api apa ammi abbu amma abba beta beti bacha bachi bachay
nahi nai nhi nahin nahe nae kya kia kyun kyu kiun kyunke kyunki q hai hain hy hein tha thi thay hun hoon ho hua hui huay hue
hoga hogi hogaya hogayi hogya hogyi hojao hojaye hota hoti hotay hote acha achha accha achi achay ache haan han haina hana
matlab mtlb mein mai mujhe mjhe mujhay mjhay tujhe tujhay tum tumhe tumhein tumhara tumhari aap ap apka apki mera meri mere
meray tera teri tere teray hamara hamari humein humari unka unki unke uska uski uske uskay iska iski iske isko usko unko inko
kar karo karna karne karte kartay karti karta karke kardo kardi kardia kardiya karlo karlia karwa karunga karungi karenge
kiya kiye raha rahi rahe rahay rha rhi rhe gaya gayi gaye gya gyi kuch kuchh kuchbhi bohot bohat bahut bht buhat boht phir phr
abhi aur lekin magar wala wali walay walon bas chal chalo chalein theek thik theekhai kaise kesay kese kaisa kaisi kesa kesi
kahan kidhar idhar udhar yahan wahan yahin wahin kaun kab jab tab kabhi sab sabko apna apni apne apnay ka ki kay ko say
bhi bhe toh tou jo jis jisko wo woh wohi yeh yehi ek iek aik dou teen pata pta patanahi dekho dekh dekha dekhna dekhlo
bol bolo bola boli bolna bolti bolta suno sun suna sahi sahih ghar khana khao khaya khani peena kal aaj paisay paise paisa
pagal bewakoof ullu kutta kutti kamina kameeni gadha jaan jaldi jao ja jana jaa jaana jaati jata jaye aao aaja aja aya aayi
aaya ayi aata aati aana ana aaye lagta lagti lagi laga lag lagao lagra lagraha lagrahi raat din subah shaam waqt log logon
larka larki larkay larkiyan shaadi shadi dost dosti pyar dil zindagi duniya baat batao bata batana batein baatein bataya sath
saath sirf zyada ziada zada thora thori thoray itna itni itne kitna kitni kitne utna jaise jesay jese aisa aise esay aisi waise
wese wesay warna agar shayad zaroor zarur bilkul bilkull ajeeb bura buri buray sasta mehnga garmi sardi pani chai roti
chahiye chahye chaiye chahta chahti sakta sakti sakte saktay sakti liye liay liya leke lena lelo lo dedo dena diya dia deti
deta rakho rakh rakhna parhna parhai parh parho samajh samjha samjhi samajhna bhool yaad neend soja sona uth utho uthna baith
bethi betha khatam shuru wapis wapas pehle pehlay baad bad mein andar bahar upar neeche neechay zaleel badtameez chup marna
mar maar mara mari marja hasna rona ronay inshallah mashallah alhamdulillah astaghfirullah wallah allah khuda hafiz salam
walaikum assalam shukriya meherbani maaf mubarak eid iftar iftari sehri desi nani dadi khala phupho mamu chacha
hum humne maine mainay tumne usne usnay unhon unhone kisi kisne kisko kis koi kyunkay warna phirse phirsay abhitak bari bara
baray chota choti chotay lambi purana naya nayi sach jhoot jhooti sachi khush khushi udaas ghussa gussa
mil jab kam din ke
jbh mien hei dou baki baaki weise waisay aisay choro jani dafa nazar dua haye kon ajao khud arey oye dono khair
hojayega paas kaam masla naam nikal saal cheez agay kaisay houn bana bohut meine horaha hora saray poora ayega ayein
karein peechay daal agaya sharam bhabi kharab subha bhej bhejo wale pait itnay gaari baje hoye keh kaha utha hogaye jee
maza ganda maa kahin araha arahi bechari ajj chotu kha doodh paani zyaada shukar kasam ussay alhamdullilah astagfirullah
ma ia na dhoom macha machao shakkar galat ghalat chapri chhapri cheapri kaafi dard pasand mushkil
""".split())
URDU -= {"bad", "say", "sun", "mar", "log", "ho", "ana", "mara", "api"}

TURKISH = set("""
tamam evet yok hayır hayir çok cok gel hocam hoca teşekkürler tesekkurler teşekkür tesekkur merhaba lütfen lutfen
abi oldu nasılsın nasilsin güzel guzel kolay gelsin günaydın gunaydin abla kanka değil degil şimdi simdi yarın yarin bugün
bugun indirim yemekhane var bir iyi peki efendim buyurun afiyet olsun görüşürüz gorusuruz selam yurt aynen
""".split()) - {"var", "bir", "yurt"}

# exist in both Urdu and English; decided by the words around them
AMBIGUOUS = set("""to is us in the so are me main hi he do ho say bad sun mar log her per par pe 
teen tab lo jo kay q men man bus sir ab ye ne ao se le diya dam bat ban app ha had bari pass""".split())

SLANG = set("""bec bc cuz idk omg wtf lol lmao lmfao tf rn tho smth ur ya bro bruh acc prob obv ngl tbh fr af deadass ok okok
okay okk ik ikr ily btw imo istg nvm pls plz plss thx ty tysm wdym wya hbu gonna wanna gotta kinda sorta lemme gimme dunno
yall alr abt sm sb msg pic pics insta snap u r n im ill ive id youre youll theyre theyll its thats whats hes shes theres
dont didnt doesnt wont cant couldnt wouldnt shouldnt isnt wasnt arent werent hasnt havent hadnt aint yeah yea yep yup nah
nope ugh ew oh ah aw aww hmm hm mhm uh um huh wow yay lowkey highkey vibe slay
tomo rlly wth bday convo yk awh stfu idek itll fomo lmk goodluck shutup smol okie oki supp yess yest omw asf fkn smtn
bussin baddie tiktok gpt""".split())

WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?")
LAUGH = re.compile(r"^(?:a?(?:ha|he|hah|ah){2,}h*a*|h+a+h+a*|k{3,}|x+d+|l+o+l+)$")


def clean(text):
    text = str(text).replace("İ", "i").replace("’", "'").lower()
    return WORD.findall(re.sub(r"<url>|@user", " ", text))


def variants(w):
    """yaaaar -> yaaaar, yaar, yar (most stretched first)"""
    out = [w]
    if re.search(r"(.)\1\1", w):
        out += [re.sub(r"(.)\1{2,}", r"\1\1", w), re.sub(r"(.)\1{2,}", r"\1", w),
                re.sub(r"(.)\1+", r"\1", w)]
    return out


def base_label(w, names):
    if w in names:
        return "name"
    if LAUGH.match(w):
        return "laugh"
    for v in variants(w):
        if v in AMBIGUOUS:
            return "?"
        if v in URDU:
            return "ur"
        if v in TURKISH:
            return "tr"
        if v in SLANG or zipf_frequency(v, "en") >= 3.0:
            return "en"
        if re.search("[çğışöü]", v) and zipf_frequency(v, "tr") >= 3.0:
            return "tr"
    return "unknown"


def label_message(words, names, cache):
    labels = [cache.setdefault(w, base_label(w, names)) for w in words]
    out = labels[:]
    for i, lab in enumerate(labels):
        if lab == "?":
            near = Counter(labels[max(0, i - 2):i] + labels[i + 1:i + 3])
            if words[i] == "ne":                     # Urdu "usne kaha", Turkish "ne oldu"
                out[i] = "tr" if near["tr"] > near["ur"] else "ur" if near["ur"] else "en"
            else:
                out[i] = "ur" if near["ur"] > near["en"] else "en"
    return out


def load_names():
    key = pd.read_csv("private/sender_key.csv")
    names = {w for n in key.name.astype(str) for w in clean(n) if len(w) > 2}
    extra = Path("private/extra_names.txt")          # optional: nicknames, one per line
    if extra.exists():
        names |= set(clean(extra.read_text(encoding="utf-8")))
    return names - URDU - AMBIGUOUS


def main():
    df = pd.read_csv("private/messages.csv")
    names, cache = load_names(), {}
    words = df.message.map(clean)
    labels = [label_message(ws, names, cache) for ws in words]
    for lang in ["ur", "en", "tr", "unknown"]:
        df[f"n_{lang}"] = [ls.count(lang) for ls in labels]
    df["has_urdu"] = df.n_ur > 0
    df.to_csv("private/labelled.csv", index=False)

    print("CHECK 1: messages per group")
    print(pd.DataFrame({"all": df.group.value_counts(),
                        "mine": df[df.sender == "me"].group.value_counts()}), "\n")
    n = df.groupby("group")[["n_ur", "n_en", "n_tr", "n_unknown"]].sum()
    print("CHECK 2: % of words recognised")
    print((100 * (1 - n.n_unknown / n.sum(axis=1))).round(1).to_string(), "\n")
    unknown = Counter(w for ws, ls in zip(words, labels) for w, l in zip(ws, ls) if l == "unknown")
    print("CHECK 3: most common unknown words (delete names before pasting)")
    print(", ".join(w for w, _ in unknown.most_common(200)))

    path = Path("private/hand_check.csv")
    if "--hand-check" in sys.argv and not path.exists():   # never overwrite finished labels
        pool = df[(df.n_ur + df.n_en + df.n_tr + df.n_unknown) > 0]
        parts = [g.sample(min(100, len(g)), random_state=210) for _, g in pool.groupby("has_urdu")]
        check = pd.concat(parts).sample(frac=1, random_state=210)
        check = check[["message"]].assign(contains_urdu_yes_no="")
        check.to_csv(path, index_label="row", encoding="utf-8-sig")


if __name__ == "__main__":
    main()
