import imaplib, email, re
from email.header import decode_header
from bs4 import BeautifulSoup
import html2text

def _decode(s):
    if not s: return ""
    if isinstance(s, bytes):
        for enc in ("utf-8","latin-1","ascii"):
            try: return s.decode(enc)
            except: pass
        return s.decode(errors="ignore")
    return s

def _dh(x):
    out = []
    for b,enc in decode_header(x or ""):
        if isinstance(b, bytes):
            try: out.append(b.decode(enc or "utf-8", errors="ignore"))
            except: out.append(b.decode("utf-8", errors="ignore"))
        else:
            out.append(b)
    return "".join(out)

def html_to_text(html):
    try:
        soup = BeautifulSoup(html, "lxml")
        for s in soup(["script","style"]): s.decompose()
        text = soup.get_text("\n", strip=True)
        if text.strip(): return text
    except Exception:
        pass
    h = html2text.HTML2Text()
    h.ignore_links = True
    h.ignore_images = True
    return h.handle(html)

OTP_RE = re.compile(r"(?<!\d)(\d{4,8})(?!\d)", re.M)

def extract_otp(text):
    m = OTP_RE.search(text or "")
    return m.group(1) if m else None

def parse_message(msg):
    subject = _dh(msg.get("Subject",""))
    frm = _dh(msg.get("From",""))
    to = _dh(msg.get("To",""))
    date = _dh(msg.get("Date",""))
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type()=="text/plain":
                body = _decode(part.get_payload(decode=True)); break
        if not body:
            for part in msg.walk():
                if part.get_content_type()=="text/html":
                    body = html_to_text(_decode(part.get_payload(decode=True))); break
    else:
        ctype = msg.get_content_type()
        payload = _decode(msg.get_payload(decode=True))
        body = payload if ctype=="text/plain" else html_to_text(payload) if ctype=="text/html" else payload
    otp = extract_otp(body)
    return {"subject":subject, "from":frm, "to":to, "date":date, "body":body, "otp":otp}

def fetch_for(host, user, pwd, address, last_uid=None, limit=10):
    M = imaplib.IMAP4_SSL(host)
    try:
        M.login(user, pwd)
        M.select("INBOX")
        typ, data = M.uid("search", None, "ALL")
        if typ!="OK": return [], last_uid
        uids = [int(x) for x in (data[0].split() if data and data[0] else [])]
        uids = uids[-limit:]
        emails, max_uid = [], last_uid
        addr_l = address.lower()
        for u in uids:
            typ, msgdata = M.uid("fetch", str(u), "(RFC822)")
            if typ!="OK": continue
            raw = msgdata[0][1]
            msg = email.message_from_bytes(raw)
            headers = (msg.get("To","")+msg.get("Cc","")+msg.get("Delivered-To","")).lower()
            if addr_l not in headers:
                continue
            info = parse_message(msg)
            info["uid"] = str(u)
            emails.append(info)
            if not max_uid or int(info["uid"])>int(max_uid):
                max_uid = info["uid"]
        emails.sort(key=lambda x:int(x["uid"]), reverse=True)
        # filter out update/update(s) subjects
        emails = [e for e in emails if not re.search(r'\bupdates?\b', (e["subject"] or ""), re.I)]
        return emails, max_uid
    finally:
        try: M.logout()
        except: pass
