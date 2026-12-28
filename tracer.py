import html
import json
import os
import requests

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
DATA_FILE = "seen_jobs.json"


def load_seen_jobs():
  if os.path.exists(DATA_FILE):
    with open(DATA_FILE, "r") as f:
      try:
        return json.load(f)
      except json.JSONDecodeError:
        return []
  return []


def save_seen_jobs(jobs):
  with open(DATA_FILE, "w") as f:
    json.dump(jobs, f, indent=2)


def send_telegram_msg(message):
  url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
  payload = {
      "chat_id": TELEGRAM_CHAT_ID,
      "text": message,
      "parse_mode": "HTML",
      "disable_web_page_preview": True,
  }
  res = requests.post(url, json=payload)
  res.raise_for_status()


def fetch_greenhouse(job_list):
  url = "https://boards-api.greenhouse.io/v1/boards/stripe/jobs"
  try:
    r = requests.get(url, timeout=10)
    if r.status_code == 200:
      data = r.json()
      for job in data.get("jobs", []):
        title = job.get("title", "")
        if (
            "fresher" in title.lower() or "intern" in title.lower()
        ) and "india" in job.get("location", {}).get("name", "").lower():
          job_list.append({
              "id": f"gh_{job.get('id')}",
              "title": title,
              "url": job.get("absolute_url"),
              "source": "Greenhouse",
          })
  except Exception as e:
    print("Greenhouse fetch error:", e)


def main():
  seen_jobs = load_seen_jobs()
  new_jobs = []

  fetch_greenhouse(new_jobs)

  for job in new_jobs:
    if job["id"] not in seen_jobs:
      msg = f"<b>{html.escape(job['title'])}</b>\n📍 Source: {job['source']}\n🔗 <a href='{job['url']}'>Apply Here</a>"
      try:
        send_telegram_msg(msg)
        seen_jobs.append(job["id"])
      except Exception as e:
        print("Telegram send error:", e)

  save_seen_jobs(seen_jobs)


if __name__ == "__main__":
  main()
