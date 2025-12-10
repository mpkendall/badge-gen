import base64
import requests
from bs4 import BeautifulSoup
import dotenv
import os

dotenv.load_dotenv()

url = "https://nescitech.org/content.aspx?page_id=210&club_id=508616&actr=3"
login_page = "https://nescitech.org/content.aspx?page_id=31&club_id=508616&action=login&sl="

def _parse_viewstate(soup):
    vs = soup.find("input", {"id": "__VIEWSTATE"})["value"] if soup.find("input", {"id": "__VIEWSTATE"}) else ""
    vsg = soup.find("input", {"id": "__VIEWSTATEGENERATOR"})["value"] if soup.find("input", {"id": "__VIEWSTATEGENERATOR"}) else ""
    ev = soup.find("input", {"id": "__EVENTVALIDATION"})["value"] if soup.find("input", {"id": "__EVENTVALIDATION"}) else ""
    return vs, vsg, ev

def login(session, headers):
    r = session.get(login_page, headers=headers)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    viewstate, viewstate_gen, eventvalidation = _parse_viewstate(soup)
    hidden_pw = base64.b64encode(os.getenv("CLUBEXPRESS_PASSWORD").encode()).decode()

    payload = {
        "__EVENTTARGET": "ctl00$ctl00$login_button",
        "__EVENTARGUMENT": "",
        "__VIEWSTATE": viewstate,
        "__VIEWSTATEGENERATOR": viewstate_gen,
        "__EVENTVALIDATION": eventvalidation,
        "ctl00$ctl00$login_name": os.getenv("CLUBEXPRESS_USERNAME"),
        "ctl00$ctl00$hiddenPassword": hidden_pw,
    }

    post_headers = headers.copy()
    post_headers["Content-Type"] = "application/x-www-form-urlencoded"

    resp = session.post(login_page, headers=post_headers, data=payload, allow_redirects=True)
    resp.raise_for_status()
    return resp

def retrieve_members(start_date="", end_date="", username=os.getenv("CLUBEXPRESS_USERNAME"), password=os.getenv("CLUBEXPRESS_PASSWORD")):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:143.0) Gecko/20100101 Firefox/143.0",
        "Referer": url,
    }

    with requests.Session() as s:
        r = s.get(url, headers=headers)
        r.raise_for_status()

        if "Login" in r.text and "ctl00_ctl00_login_name" in r.text:
            if not username or not password:
                raise RuntimeError("Login required. Call retrieve_members with username and password.")
            login_resp = login(s, headers)
            r = s.get(url, headers=headers)
            r.raise_for_status()

        soup = BeautifulSoup(r.text, "html.parser")
        viewstate = soup.find("input", {"id": "__VIEWSTATE"})["value"] if soup.find("input", {"id": "__VIEWSTATE"}) else ""
        viewstate_gen = soup.find("input", {"id": "__VIEWSTATEGENERATOR"})["value"] if soup.find("input", {"id": "__VIEWSTATEGENERATOR"}) else ""
        eventvalidation = soup.find("input", {"id": "__EVENTVALIDATION"})["value"] if soup.find("input", {"id": "__EVENTVALIDATION"}) else ""

        payload = {
            "__EVENTTARGET": "ctl00$ctl00$export_button",
            "__EVENTARGUMENT": "",
            "__VIEWSTATE": viewstate,
            "__VIEWSTATEGENERATOR": viewstate_gen,
            "__EVENTVALIDATION": eventvalidation,
            "export_type": "ActiveMembers",
            "ctl00$ctl00$start_date": start_date,
            "ctl00$ctl00$end_date": end_date,
            "ctl00$ctl00$mailing_list_category_dropdown": "-1",
            "ctl00$ctl00$title_dropdown": "-1",
        }

        post_headers = headers.copy()
        post_headers["Content-Type"] = "application/x-www-form-urlencoded"

        resp = s.post(url, headers=post_headers, data=payload)
        resp.raise_for_status()
        return resp.text
