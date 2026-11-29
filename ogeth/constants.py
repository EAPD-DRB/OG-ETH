"""
Mappings from the IFPRI SAM's codes to the multi-industry model's
industries (PROD_DICT, in OG-Core's order, the last being the numeraire) and
consumption goods (CONS_DICT, in the order of the overlay's alpha_c).

input_output.py builds the overlay from them, and ogclews-link reads them
(as literal dicts) to find the electricity industry and good. Household
purchases of "cchem" (chemicals and petroleum) are split between Fuels and
Other non-durables (input_output.PETROLEUM_SHARE).
"""

PROD_DICT = {
    "Agriculture": [
        "amaiz",
        "arice",
        "aocer",
        "apuls",
        "aoils",
        "aroot",
        "avege",
        "asugr",
        "atoba",
        "acott",
        "afrui",
        "acoff",
        "aocrp",
        "acatt",
        "apoul",
        "aoliv",
        "afore",
        "afish",
    ],
    "Mining": [
        "amine",
    ],
    "Manufacturing": [
        "afood",
        "abeve",
        "atext",
        "awood",
        "achem",
        "anmet",
        "ametl",
        "amach",
        "aoman",
    ],
    "Electricity": [
        "aelec",
    ],
    "Water": [
        "awatr",
    ],
    "Trade and transport": [
        "atrad",
        "atran",
    ],
    "Services": [
        "ahotl",
        "acomm",
        "afsrv",
        "areal",
        "absrv",
        "apadm",
        "aeduc",
        "aheal",
        "aosrv",
    ],
    "Construction": [
        "acons",
    ],
}

CONS_DICT = {
    "Food": [
        "cmaiz",
        "crice",
        "cocer",
        "cpuls",
        "coils",
        "croot",
        "cvege",
        "csugr",
        "ctoba",
        "ccott",
        "cfrui",
        "ccoff",
        "cocrp",
        "ccatt",
        "cpoul",
        "coliv",
        "cfish",
        "cfood",
        "cbeve",
    ],
    "Electricity": [
        "celec",
    ],
    "Fuels": [
        "cfore",
        "cchem",
    ],
    "Water": [
        "cwatr",
    ],
    "Other non-durables": [
        "ctext",
        "cwood",
        "cchem",
        "cmine",
    ],
    "Durables": [
        "cnmet",
        "cmetl",
        "cmach",
        "coman",
        "ccons",
    ],
    "Services": [
        "ctrad",
        "ctran",
        "chotl",
        "ccomm",
        "cfsrv",
        "creal",
        "cbsrv",
        "cpadm",
        "ceduc",
        "cheal",
        "cosrv",
    ],
}
