"""Validate local ABSA annotations and export aspect presence by review."""
import argparse
import csv
import os
from pathlib import Path
import tempfile

ASPECTS = ("보습", "기능", "밀착", "가격", "향", "편의성", "기타", "외형", "포장", "품질", "피부")


def read_reviews(path):
    groups = {}
    count = 0
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        header = next(reader, [])
        if len(set(header)) != len(header) or not {"text", "aspect", "label"} <= set(header):
            raise ValueError("고유한 열 이름과 text, aspect, label 열이 필요합니다.")
        positions = [header.index(name) for name in ("text", "aspect", "label")]
        for row in reader:
            line = reader.line_num
            if len(row) != len(header):
                raise ValueError(f"{line}행: 열 개수가 헤더와 다릅니다.")
            text, aspect, sentiment = (row[i] for i in positions)
            if not text.strip():
                raise ValueError(f"{line}행: text가 비어 있습니다.")
            if aspect not in ASPECTS:
                raise ValueError(f"{line}행: 허용되지 않은 aspect {aspect!r}.")
            if sentiment not in ("0", "1"):
                raise ValueError(f"{line}행: label은 0 또는 1이어야 합니다.")
            groups.setdefault(text, set()).add(aspect)
            count += 1
    if not count:
        raise ValueError("데이터 행이 없습니다.")
    return count, groups


def export(path, groups):
    # Publish a fully written file exclusively, even if two exports race.
    output = tempfile.NamedTemporaryFile(dir=path.parent, mode="w", newline="",
                                         encoding="utf-8-sig", delete=False)
    try:
        with output:
            writer = csv.writer(output)
            writer.writerow(("text", *ASPECTS))
            for text in sorted(groups):
                writer.writerow([text, *(int(aspect in groups[text]) for aspect in ASPECTS)])
        os.link(output.name, path)
    finally:
        Path(output.name).unlink()


def main():
    parser = argparse.ArgumentParser(description="리뷰별 11개 속성의 존재 여부 검사 및 집계")
    parser.add_argument("input", type=Path, help="UTF-8 CSV (text, aspect, label)")
    parser.add_argument("--output", type=Path, help="결과를 저장할 새 CSV 경로")
    args = parser.parse_args()
    try:
        count, groups = read_reviews(args.input)
        if args.output is not None:
            export(args.output, groups)
    except FileExistsError:
        parser.exit(1, "오류: 출력 경로가 이미 존재합니다. 새 경로를 지정하세요.\n")
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(1, f"오류: {exc}\n")

    pairs = sum(map(len, groups.values()))
    print(f"입력 {count}행 · 고유 원문 {len(groups)}개 · 원문-속성 쌍 {pairs}개 · 중복 {count - pairs}행")
    for aspect in ASPECTS:
        print(f"{aspect}: {sum(aspect in tags for tags in groups.values())}")


if __name__ == "__main__":
    main()
