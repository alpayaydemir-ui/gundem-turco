"""Haber süzgecinin İngilizce kalıpları (grup adları suzgec.py ile aynıdır; denetle.py onlara bakar). Metin küçük harfe indirilmiş gelir."""
import re

ORGUT = r"isis\b|islamic state|al.?qaeda|hamas\b|hezbollah|proud boys|atomwaffen|kkk\b|ku klux klan"
KIRMIZI = {
    "örgüt övgüsü": rf"(glory to|long live|heroic|heroes of) (the )?({ORGUT})",
    "çocuk ve cinsel suç": r"rape\w*|sexual(ly)? (assault|abuse|exploit)\w*|molest\w*|child (abuse|porn\w*)",
    "intihar": r"suicid\w*|self.harm",
    "bahis": r"sportsbook|betting|gambling|casinos?\b|wager\w*|parlay",
    "yatırım tavsiyesi": r"price target|strong buy|guaranteed (return|profit)s?|(buy|sell) (now|today|this stock|these stocks)|you should (buy|sell|invest)|time to (buy|sell)",
    "hakaret": r"idiots?\b|morons?\b|scumbags?|traitors?\b|retard\w*",
    "yayın yasağı": r"gag order|sealed (record|document|indictment)s?",
}
COCUK = re.compile(r"\b(?:1[0-7]|[1-9])-year-old [A-Z][a-z]+ [A-Z][a-z]+")      # "15-year-old John Smith": 18 yaş altının adı
SARI = {
    "terör": rf"terroris[tm]\w*|{ORGUT}",
    "yargı": r"courts?\b|judges?\b|trials?\b|arrest\w*|detain\w*|jail\w*|prison\w*|prosecut\w*|lawsuits?|sued\b|indict\w*|fraud\w*|corrupt\w*|charged with|convict\w*|alleged crime",
    "savaş ve güvenlik": r"wars?\b|militar\w*|missiles?|weapons?|attack\w*|troops|soldiers?|hostages?|airstrikes?|shooting\w*|gunman",
    "can kaybı ve afet": r"dead\b|deaths?\b|died\b|killed|injur\w*|wildfires?|floods?\b|flooding|earthquakes?|hurricanes?|tornado\w*|explosions?|crash\w*",
    "inanç, köken, göç": r"muslims?|jewish|jews\b|christians?|black americans?|latinos?|hispanic\w*|immigra\w*|migrants?|refugees?|asylum|deport\w*|abortions?|transgender",
    "doğrulanmamış": r"alleged\w*|reportedly|rumou?rs?|unconfirmed|leaked",
    "siyaset": r"president\w*|white house|congress\w*|senat\w*|democrats?|republicans?|gop\b|elections?|governors?|trump|vance|protest\w*|supreme court|shutdown",
}
YANLI = r"disgrace\w*|shameful|outrageous|dictator\w*|regime\b|radical (left|right)|slams?\b|destroys?\b|humiliat\w*|so-called|puppet|witch hunt|evil\b"
NOT = {"yargı": "Everyone is presumed innocent unless proven guilty.", "doğrulanmamış": "Claims belong to the outlet that reported them."}
SUCLAMA = r"is guilty|murderer|the killer|thief\b|crook\b|criminal (president|senator|governor)"
ATIF = r"\b(according to|said|says|reports?|reported|announced|data from|told)\b"
