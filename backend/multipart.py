from email.parser import BytesParser
from email.policy import HTTP


def parse_file(content_type: str, body: bytes, field: str = "file"):
    raw = f"Content-Type: {content_type}\r\n\r\n".encode() + body
    message = BytesParser(policy=HTTP).parsebytes(raw)

    if not message.is_multipart():
        return None, None

    for part in message.iter_parts():
        if part.get_param("name", header="content-disposition") == field:
            return fix_name(part.get_filename()), part.get_payload(decode=True)

    return None, None


def fix_name(name):
    if name is None:
        return None
    try:
        return name.encode("ascii", "surrogateescape").decode("utf-8")
    except UnicodeError:
        return name.encode("utf-8", "surrogateescape").decode("utf-8", "replace")