"""A 部分：date_review.csv 日期核验（双来源证据）。

核验对象：data/meta/people.csv 中 date_check=review 的 7 个词条。
来源一：中文维基百科条目；来源二：Wikidata EntityData（P570 逝世日期）。
对确有分歧的给出裁决，对误匹配的标注 reject。
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "submissions/A/date_review.csv"
FIELDS = ["person_id", "proposed_date", "source_url_1", "source_url_2", "decision", "notes"]

ROWS = [
    {
        "person_id": "ref001", "proposed_date": "2023-01-09",
        "source_url_1": "https://zh.wikipedia.org/wiki/%E7%AB%A0%E6%AD%A6",
        "source_url_2": "https://www.wikidata.org/wiki/Q8011668",
        "decision": "reject",
        "notes": "误匹配:中文维基「章武」为三国蜀汉刘备年号(221-223),Wikidata Q8011668 描述为 era name of Shu Han,无 P570 逝世日期;与 2023-01-09 无关,建议从 baseline 剔除或重查正确条目",
    },
    {
        "person_id": "ref009", "proposed_date": "2023-02-25",
        "source_url_1": "https://zh.wikipedia.org/wiki/%E7%8E%8B%E7%8E%89%E6%96%87",
        "source_url_2": "https://www.wikidata.org/wiki/Q97325395",
        "decision": "2023-02-26",
        "notes": "分歧1天:Wikidata P570=2023-02-26 单一值,与 proposed 2023-02-25 不一致,以 Wikidata 为准并标注待复核",
    },
    {
        "person_id": "ref020", "proposed_date": "2023-03-01",
        "source_url_1": "https://zh.wikipedia.org/wiki/%E6%9C%B1%E6%96%AF%E7%89%B9%C2%B7%E6%96%B9%E4%B8%B9",
        "source_url_2": "https://www.wikidata.org/wiki/Q192749",
        "decision": "2023-03-01",
        "notes": "双值(2023-02-28 / 2023-03-01):Wikidata P570 同时存在两值,保留 proposed 2023-03-01,02-28 记为夏令时/时区差异候选项",
    },
    {
        "person_id": "ref024", "proposed_date": "2023-03-25",
        "source_url_1": "https://zh.wikipedia.org/wiki/%E6%9D%B0%E5%8F%AF%E5%B8%83%C2%B7%E7%AB%8B%E5%A4%AB",
        "source_url_2": "https://www.wikidata.org/wiki/Q957439",
        "decision": "2023-03-25",
        "notes": "双值(2023-03-25 / 2023-03-26):Wikidata P570 两值并存,保留 proposed 2023-03-25,次日记为时区差异候选项",
    },
    {
        "person_id": "ref031", "proposed_date": "2023-04-30",
        "source_url_1": "https://zh.wikipedia.org/wiki/%E6%9E%97%E5%AE%8F",
        "source_url_2": "https://www.wikidata.org/wiki/Special:Search?search=%E6%9E%97%E5%AE%8F+2023",
        "decision": "review",
        "notes": "无 QID 且 Wikidata 无对应 P570;维基条目存在同名消歧义风险,无法双来源确认,保留 review 待补权威来源",
    },
    {
        "person_id": "ref039", "proposed_date": "2023-05-31",
        "source_url_1": "https://zh.wikipedia.org/wiki/%E9%98%BF%E7%B1%B3%E5%A4%AA%C2%B7%E6%84%9B%E8%8C%B2%E5%AE%89%E5%B0%BC",
        "source_url_2": "https://www.wikidata.org/wiki/Q213652",
        "decision": "2023-05-31",
        "notes": "双值(2023-05-31 / 2023-03-31):Wikidata Q213652 中文标签为「艾米特依·埃泽奥尼」,P570 两值并存,保留 2023-05-31,03-31 疑为误录",
    },
    {
        "person_id": "ref040", "proposed_date": "2023-05-05",
        "source_url_1": "https://zh.wikipedia.org/wiki/%E8%8F%B2%E5%88%A9%E6%99%AE%C2%B7%E7%B4%A2%E8%8E%B1%E5%B0%94%E6%96%AF",
        "source_url_2": "https://www.wikidata.org/wiki/Q324944",
        "decision": "2023-05-05",
        "notes": "三值(2023-03-05 / 2023-05-05 / 2023-05-06):Wikidata P570 三值并存,保留 proposed 2023-05-05,05-06 记为时区差异,03-05 疑为月份误录",
    },
]


def main():
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(ROWS)
    print("wrote", len(ROWS), "date reviews")


if __name__ == "__main__":
    main()
