import html
import json
import os
import urllib.parse
import urllib.request
from collections import defaultdict


def send_telegram(message: str, token: str | None = None, chat_id: str | None = None) -> bool:
    """Send an HTML Telegram message when bot credentials are configured."""
    token = (token or os.getenv("TELEGRAM_BOT_TOKEN", "")).strip()
    chat_id = (chat_id or os.getenv("TELEGRAM_CHAT_ID", "")).strip()
    if not token or not chat_id:
        return False
    payload = urllib.parse.urlencode({
        "chat_id": chat_id,
        "text": message[:4096],
        "parse_mode": "HTML",
        "disable_web_page_preview": "true",
    }).encode("utf-8")
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=payload,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            result = json.loads(response.read().decode("utf-8"))
            return bool(result.get("ok"))
    except Exception:
        return False


def format_inventory_message(device_name: str, model: str, apps: list, checked_at: str,
                             title: str = "Инвентаризация приложений",
                             added: list | None = None, removed: list | None = None) -> str:
    groups = defaultdict(list)
    source = apps if added is None and removed is None else (added or [])
    for app in source:
        if isinstance(app, dict):
            groups[str(app.get("category") or "Другие")].append(str(app.get("name") or "Неизвестное приложение"))
    lines = [
        f"📱 <b>RATNIK · {html.escape(title)}</b>",
        f"Устройство: <b>{html.escape(device_name[:80])}</b>",
        f"Модель: {html.escape(model[:100] or 'не указана')}",
    ]
    if added is not None or removed is not None:
        lines.append(f"Добавлено приложений: <b>{len(added or [])}</b>")
        lines.append(f"Удалено приложений: <b>{len(removed or [])}</b>")
    for category in ("Банки", "Криптобиржи", "Криптокошельки", "Маркетплейсы"):
        names = groups.get(category, [])
        if names:
            lines.append("")
            lines.append(f"<b>{html.escape(category)}</b>")
            lines.extend(f"• {html.escape(name)}" for name in sorted(names))
    if added is not None and removed is not None and removed:
        removed_groups = defaultdict(list)
        for app in removed:
            if isinstance(app, dict):
                removed_groups[str(app.get("category") or "Другие")].append(str(app.get("name") or "Неизвестное приложение"))
        lines.append("")
        lines.append("<b>Удалены</b>")
        for category in ("Банки", "Криптобиржи", "Криптокошельки", "Маркетплейсы"):
            names = removed_groups.get(category, [])
            if names:
                lines.append(f"{html.escape(category)}: " + ", ".join(html.escape(n) for n in sorted(names)))
    lines.extend(["", f"Всего в списке: <b>{len(apps)}</b>", f"Проверено: {html.escape(checked_at or 'время не указано')}"])
    message = "\n".join(lines)
    return message if len(message) <= 4096 else message[:4080] + "…"
