import csv
import hashlib
import re
from pathlib import Path
from typing import TypedDict


PROJECT_DIR = Path(__file__).resolve().parent.parent
SEGMENTS_CSV = PROJECT_DIR / "data" / "segments.csv"
NODES_CSV = PROJECT_DIR / "data" / "nodes.csv"
MIN_OCCURRENCES = 2

AMBIGUOUS_ALIAS_BLACKLIST = {
    "昭王",
    "惠王",
    "武安君",
    "秦王",
    "齊王",
    "趙王",
    "燕王",
}

SOURCE_CHAPTERS = {
    "呂不韋列傳(至秦王十年)_史記.txt": "呂不韋列傳",
    "廉頗藺相如列傳_史記.txt": "廉頗藺相如列傳",
    "李斯列傳(至秦王二十餘年并天下)_史記.txt": "李斯列傳",
    "樂毅列傳_史記.txt": "樂毅列傳",
    "燕易王至燕王喜_燕召公世家_史記.txt": "燕召公世家",
    "田單列傳_史記.txt": "田單列傳",
    "荊軻_刺客列傳_史記.txt": "刺客列傳",
    "趙肅侯至趙幽繆王_趙世家_史記.txt": "趙世家",
    "齊威王至齊王建_田敬仲完世家_史記.txt": "田敬仲完世家",
}


class Person(TypedDict):
    label: str
    aliases: tuple[str, ...]
    state_tags: tuple[str, ...]
    role: str


class MentionCount(TypedDict):
    segment_mentions: int
    total_mentions: int
    source_files: set[str]


PERSONS: list[Person] = [
    {
        "label": "呂不韋",
        "aliases": ("不韋",),
        "state_tags": ("秦", "趙"),
        "role": "商人；秦相國",
    },
    {
        "label": "子楚",
        "aliases": ("秦莊襄王", "莊襄王"),
        "state_tags": ("秦", "趙"),
        "role": "秦王；曾為趙國人質",
    },
    {
        "label": "秦始皇",
        "aliases": ("秦王政", "子政"),
        "state_tags": ("秦", "趙"),
        "role": "秦王；皇帝",
    },
    {
        "label": "秦孝文王",
        "aliases": ("孝文王", "安國君"),
        "state_tags": ("秦",),
        "role": "秦太子；秦王",
    },
    {
        "label": "秦昭王",
        "aliases": (),
        "state_tags": ("秦",),
        "role": "秦王",
    },
    {
        "label": "秦惠王",
        "aliases": (),
        "state_tags": ("秦",),
        "role": "秦王",
    },
    {
        "label": "秦武王",
        "aliases": (),
        "state_tags": ("秦",),
        "role": "秦王",
    },
    {
        "label": "華陽夫人",
        "aliases": ("華陽太后",),
        "state_tags": ("秦",),
        "role": "秦王后；秦太后",
    },
    {
        "label": "夏姬",
        "aliases": ("夏太后",),
        "state_tags": ("秦",),
        "role": "秦太后",
    },
    {
        "label": "嫪毐",
        "aliases": (),
        "state_tags": ("秦",),
        "role": "秦國權臣",
    },
    {
        "label": "李斯",
        "aliases": (),
        "state_tags": ("秦",),
        "role": "秦丞相",
    },
    {
        "label": "荀卿",
        "aliases": (),
        "state_tags": ("齊", "楚"),
        "role": "儒者；稷下學士",
    },
    {
        "label": "信陵君",
        "aliases": ("魏無忌",),
        "state_tags": ("魏",),
        "role": "魏公子；政治家",
    },
    {
        "label": "春申君",
        "aliases": ("黃歇",),
        "state_tags": ("楚",),
        "role": "楚相國",
    },
    {
        "label": "平原君",
        "aliases": ("趙勝",),
        "state_tags": ("趙",),
        "role": "趙公子；政治家",
    },
    {
        "label": "孟嘗君",
        "aliases": ("田文",),
        "state_tags": ("齊",),
        "role": "齊公子；政治家",
    },
    {
        "label": "廉頗",
        "aliases": (),
        "state_tags": ("趙", "魏"),
        "role": "趙將",
    },
    {
        "label": "藺相如",
        "aliases": ("相如",),
        "state_tags": ("趙",),
        "role": "趙上卿",
    },
    {
        "label": "繆賢",
        "aliases": (),
        "state_tags": ("趙",),
        "role": "趙宦者令",
    },
    {
        "label": "趙肅侯",
        "aliases": (),
        "state_tags": ("趙",),
        "role": "趙王",
    },
    {
        "label": "趙武靈王",
        "aliases": ("武靈王", "主父"),
        "state_tags": ("趙",),
        "role": "趙王",
    },
    {
        "label": "趙惠文王",
        "aliases": (),
        "state_tags": ("趙",),
        "role": "趙王",
    },
    {
        "label": "趙孝成王",
        "aliases": (),
        "state_tags": ("趙",),
        "role": "趙王",
    },
    {
        "label": "趙悼襄王",
        "aliases": (),
        "state_tags": ("趙",),
        "role": "趙王",
    },
    {
        "label": "趙王遷",
        "aliases": ("趙幽繆王",),
        "state_tags": ("趙",),
        "role": "趙王",
    },
    {
        "label": "趙奢",
        "aliases": (),
        "state_tags": ("趙",),
        "role": "趙將",
    },
    {
        "label": "趙括",
        "aliases": (),
        "state_tags": ("趙",),
        "role": "趙將",
    },
    {
        "label": "李牧",
        "aliases": (),
        "state_tags": ("趙",),
        "role": "趙將",
    },
    {
        "label": "李兌",
        "aliases": (),
        "state_tags": ("趙",),
        "role": "趙相",
    },
    {
        "label": "龐煖",
        "aliases": (),
        "state_tags": ("趙",),
        "role": "趙將",
    },
    {
        "label": "樂乘",
        "aliases": (),
        "state_tags": ("趙", "燕"),
        "role": "將領",
    },
    {
        "label": "公子成",
        "aliases": (),
        "state_tags": ("趙",),
        "role": "趙公子；相國",
    },
    {
        "label": "公子章",
        "aliases": ("趙章",),
        "state_tags": ("趙",),
        "role": "趙公子",
    },
    {
        "label": "趙豹",
        "aliases": (),
        "state_tags": ("趙",),
        "role": "趙公子；相國",
    },
    {
        "label": "趙固",
        "aliases": (),
        "state_tags": ("趙",),
        "role": "趙代相",
    },
    {
        "label": "樓緩",
        "aliases": (),
        "state_tags": ("趙", "秦"),
        "role": "趙相；秦臣",
    },
    {
        "label": "王齮",
        "aliases": (),
        "state_tags": ("秦",),
        "role": "秦將",
    },
    {
        "label": "王賁",
        "aliases": (),
        "state_tags": ("秦",),
        "role": "秦將",
    },
    {
        "label": "王翦",
        "aliases": (),
        "state_tags": ("秦",),
        "role": "秦將",
    },
    {
        "label": "王齕",
        "aliases": (),
        "state_tags": ("秦",),
        "role": "秦將",
    },
    {
        "label": "燕易王",
        "aliases": (),
        "state_tags": ("燕",),
        "role": "燕王",
    },
    {
        "label": "燕王噲",
        "aliases": ("燕噲",),
        "state_tags": ("燕",),
        "role": "燕王",
    },
    {
        "label": "燕昭王",
        "aliases": (),
        "state_tags": ("燕",),
        "role": "燕王",
    },
    {
        "label": "燕惠王",
        "aliases": (),
        "state_tags": ("燕",),
        "role": "燕王",
    },
    {
        "label": "燕武成王",
        "aliases": (),
        "state_tags": ("燕",),
        "role": "燕王",
    },
    {
        "label": "燕孝王",
        "aliases": (),
        "state_tags": ("燕",),
        "role": "燕王",
    },
    {
        "label": "燕王喜",
        "aliases": (),
        "state_tags": ("燕",),
        "role": "燕王",
    },
    {
        "label": "樂毅",
        "aliases": ("昌國君",),
        "state_tags": ("燕", "趙"),
        "role": "燕將；趙客卿",
    },
    {
        "label": "樂羊",
        "aliases": (),
        "state_tags": ("魏",),
        "role": "魏將",
    },
    {
        "label": "騎劫",
        "aliases": (),
        "state_tags": ("燕",),
        "role": "燕將",
    },
    {
        "label": "田單",
        "aliases": ("安平君",),
        "state_tags": ("齊",),
        "role": "齊將；齊相",
    },
    {
        "label": "將渠",
        "aliases": (),
        "state_tags": ("燕",),
        "role": "燕大夫",
    },
    {
        "label": "劇辛",
        "aliases": (),
        "state_tags": ("燕",),
        "role": "燕將",
    },
    {
        "label": "蘇代",
        "aliases": (),
        "state_tags": ("燕", "齊"),
        "role": "游說之士",
    },
    {
        "label": "蘇秦",
        "aliases": (),
        "state_tags": ("燕", "齊"),
        "role": "游說之士",
    },
    {
        "label": "荊軻",
        "aliases": ("荊卿", "慶卿"),
        "state_tags": ("衛", "燕", "齊"),
        "role": "游俠；刺客",
    },
    {
        "label": "田光",
        "aliases": (),
        "state_tags": ("燕",),
        "role": "燕處士",
    },
    {
        "label": "高漸離",
        "aliases": ("髙漸離", "漸離"),
        "state_tags": ("燕",),
        "role": "樂師；荊軻友人",
    },
    {
        "label": "魯句踐",
        "aliases": (),
        "state_tags": ("趙",),
        "role": "游俠",
    },
    {
        "label": "蓋聶",
        "aliases": (),
        "state_tags": ("趙",),
        "role": "劍客",
    },
    {
        "label": "鞠武",
        "aliases": (),
        "state_tags": ("燕",),
        "role": "燕太傅",
    },
    {
        "label": "樊於期",
        "aliases": ("樊將軍",),
        "state_tags": ("秦", "燕"),
        "role": "秦將；燕太子丹門客",
    },
    {
        "label": "秦舞陽",
        "aliases": (),
        "state_tags": ("燕",),
        "role": "燕勇士",
    },
    {
        "label": "太子丹",
        "aliases": ("子丹",),
        "state_tags": ("燕", "趙", "秦"),
        "role": "燕太子",
    },
    {
        "label": "齊威王",
        "aliases": (),
        "state_tags": ("齊",),
        "role": "齊王",
    },
    {
        "label": "齊宣王",
        "aliases": (),
        "state_tags": ("齊",),
        "role": "齊王",
    },
    {
        "label": "齊湣王",
        "aliases": (),
        "state_tags": ("齊",),
        "role": "齊王",
    },
    {
        "label": "齊襄王",
        "aliases": (),
        "state_tags": ("齊",),
        "role": "齊王",
    },
    {
        "label": "齊王建",
        "aliases": (),
        "state_tags": ("齊",),
        "role": "齊王",
    },
    {
        "label": "田忌",
        "aliases": (),
        "state_tags": ("齊",),
        "role": "齊將",
    },
    {
        "label": "田嬰",
        "aliases": (),
        "state_tags": ("齊",),
        "role": "齊相",
    },
    {
        "label": "騶忌",
        "aliases": ("騶忌子",),
        "state_tags": ("齊",),
        "role": "齊相；改革家",
    },
    {
        "label": "騶衍",
        "aliases": (),
        "state_tags": ("齊",),
        "role": "陰陽家；稷下學士",
    },
    {
        "label": "淳于髡",
        "aliases": (),
        "state_tags": ("齊",),
        "role": "稷下學士",
    },
    {
        "label": "田駢",
        "aliases": (),
        "state_tags": ("齊",),
        "role": "稷下學士",
    },
    {
        "label": "接子",
        "aliases": (),
        "state_tags": ("齊",),
        "role": "稷下學士",
    },
    {
        "label": "慎到",
        "aliases": (),
        "state_tags": ("齊",),
        "role": "法家；稷下學士",
    },
    {
        "label": "環淵",
        "aliases": (),
        "state_tags": ("齊",),
        "role": "稷下學士",
    },
    {
        "label": "君王后",
        "aliases": (),
        "state_tags": ("齊",),
        "role": "齊王后",
    },
    {
        "label": "宋王偃",
        "aliases": (),
        "state_tags": ("宋",),
        "role": "宋王",
    },
]


def person_id(label: str) -> str:
    digest = hashlib.sha256(label.encode("utf-8")).hexdigest()[:12]
    return f"person_{digest}"


def make_mention_pattern(person: Person) -> re.Pattern[str]:
    names = {person["label"], *person["aliases"]}
    invalid_aliases = names & AMBIGUOUS_ALIAS_BLACKLIST
    if invalid_aliases:
        raise ValueError(f"Ambiguous aliases are not allowed: {sorted(invalid_aliases)}")
    alternatives = sorted(names, key=lambda name: (-len(name), name))
    return re.compile("|".join(re.escape(name) for name in alternatives))


def main() -> None:
    mentions: dict[str, MentionCount] = {
        person["label"]: MentionCount(
            segment_mentions=0,
            total_mentions=0,
            source_files=set(),
        )
        for person in PERSONS
    }
    patterns = {
        person["label"]: make_mention_pattern(person) for person in PERSONS
    }

    with SEGMENTS_CSV.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        required_fields = {"source_file", "segment_number", "text"}
        if not reader.fieldnames or not required_fields.issubset(reader.fieldnames):
            raise ValueError(
                f"{SEGMENTS_CSV} must contain columns: "
                f"{', '.join(sorted(required_fields))}"
            )

        for row in reader:
            source_file = row["source_file"]
            if source_file not in SOURCE_CHAPTERS:
                raise ValueError(f"No chapter mapping configured for {source_file!r}")

            text = row["text"]
            for person in PERSONS:
                matches = list(patterns[person["label"]].finditer(text))
                if matches:
                    counts = mentions[person["label"]]
                    counts["segment_mentions"] += 1
                    counts["total_mentions"] += len(matches)
                    counts["source_files"].add(source_file)

    with NODES_CSV.open("w", encoding="utf-8-sig", newline="") as output:
        fields = (
            "node_id",
            "label",
            "aliases",
            "state_tags",
            "role",
            "source_chapters",
            "segment_mentions",
            "total_mentions",
            "source_files",
        )
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()

        for person in sorted(PERSONS, key=lambda item: item["label"]):
            label = person["label"]
            counts = mentions[label]
            if counts["total_mentions"] < MIN_OCCURRENCES:
                continue

            files = sorted(counts["source_files"])
            writer.writerow(
                {
                    "node_id": person_id(label),
                    "label": label,
                    "aliases": "; ".join(person["aliases"]),
                    "state_tags": "; ".join(person["state_tags"]),
                    "role": person["role"],
                    "source_chapters": "; ".join(
                        sorted({SOURCE_CHAPTERS[source_file] for source_file in files})
                    ),
                    "segment_mentions": counts["segment_mentions"],
                    "total_mentions": counts["total_mentions"],
                    "source_files": "; ".join(files),
                }
            )


if __name__ == "__main__":
    main()
