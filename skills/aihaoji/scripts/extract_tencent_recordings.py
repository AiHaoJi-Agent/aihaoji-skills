"""从腾讯会议分享文本提取录制地址、标题和访问密码。"""

import json
import re
import sys
from urllib.parse import SplitResult, urlsplit

LINK = re.compile(
    r"""https?://(?:(?!(?:录制(?:文件)?|日期|(?:访问|观看)?密码)[：:])[^\s<>'"“”‘’()[\]（）。，、；;,])+"""
    r"""|(?<![\w.])xhslink\.(?:com|cn)/[^\s<>'"。，、；;,]+""",
    re.IGNORECASE,
)
RECORDING_PATH = re.compile(r"/(?:crm|cw)/[A-Za-z0-9_-]+/?")
TITLE = re.compile(r"^[ \t]*录制[ \t]*[：:][ \t]*([^\r\n]+)", re.MULTILINE)
NEXT_RECORDING = re.compile(r"录制[ \t]*[：:]")
PASSWORD = re.compile(r"(?:访问|观看)?密码\s*[：:]\s*([A-Za-z0-9]{1,32})(?![A-Za-z0-9_-])")


def extract_recordings(text: str) -> list[dict[str, str]]:
    """按输入顺序提取录制；密码只关联本条链接。"""
    matches = list(LINK.finditer(text))
    recordings: dict[str, tuple[SplitResult, str, bool]] = {}
    for index, match in enumerate(matches):
        try:
            url = urlsplit(match.group().rstrip("."))
        except ValueError:
            continue
        if url.netloc.lower() != "meeting.tencent.com" or not RECORDING_PATH.fullmatch(url.path):
            continue

        prev_end = matches[index - 1].end() if index else 0
        titles = TITLE.findall(text[prev_end:match.start()])
        next_start = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        following = text[match.end():min(next_start, match.end() + 120)]
        password_match = PASSWORD.search(NEXT_RECORDING.split(following, maxsplit=1)[0])
        password = password_match.group(1) if password_match else ""
        if password and password not in url.query.split("&"):
            url = url._replace(query="&".join(filter(None, (url.query, password))))

        path = url.path.rstrip("/")
        title = titles[-1].strip() if titles else ""
        if path in recordings:
            previous, previous_title, previous_password = recordings[path]
            if previous_password or (not password and previous.query):
                url = previous
            title = previous_title or title
        else:
            previous_password = False
        recordings[path] = (url, title, previous_password or bool(password))
    return [{"url": url.geturl(), "title": title} for url, title, _ in recordings.values()]


if __name__ == "__main__":
    print(json.dumps(extract_recordings(sys.stdin.read()), ensure_ascii=False))
