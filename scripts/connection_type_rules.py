"""Substring rules for classifying classical Chinese edge quotations."""


KEYWORD_RULES = {
    "Military": (
        "兵",
        "軍",
        "伐",
        "攻",
        "擊",
        "战",
        "戰",
        "圍",
        "师",
        "師",
        "敗",
        "勝",
        "滅",
        "侵",
        "拔",
        "發兵",
        "引兵",
        "出兵",
        "將兵",
        "屯兵",
    ),
    "Court Crisis": (
        "弑",
        "弒",
        "篡",
        "廢太子",
        "廢王",
        "廢立",
        "易太子",
        "立太子",
        "爭立",
        "自立",
        "謀反",
        "叛亂",
        "作亂",
        "劫王",
        "囚王",
        "逐君",
        "內亂",
        "政變",
        "奪位",
        "刺殺",
        "刺秦王",
        "劫秦王",
        "殺君",
        "殺王",
    ),
    "Espionage/Rumor": (
        "反間",
        "間諜",
        "間者",
        "離間",
        "使間",
        "用間",
        "設間",
        "間秦",
        "間趙",
        "間燕",
        "間齊",
        "間其",
        "間之",
        "讒言",
        "讒",
        "譖",
        "謗",
        "流言",
        "謠言",
        "傳言",
        "誣告",
        "誣陷",
        "刺探",
        "探聽",
        "闚",
        "窺",
        "密報",
        "密使",
    ),
}


def classify_quote(quote_text: str) -> tuple[dict[str, bool], str]:
    flags = {
        category: any(keyword in quote_text for keyword in keywords)
        for category, keywords in KEYWORD_RULES.items()
    }
    matches = [category for category in KEYWORD_RULES if flags[category]]
    if not matches:
        return flags, "General/Diplomatic"
    if len(matches) == 1:
        return flags, matches[0]
    return flags, f"Mix ({', '.join(matches)})"


def connection_group(connection_type: str) -> str:
    return "Mix" if connection_type.startswith("Mix (") else connection_type
