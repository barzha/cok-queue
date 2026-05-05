def request_phone_kb():
    return {
        "Type": "keyboard",
        "DefaultHeight": False,
        "min_api_version": "3",
        "Buttons": [
            {
                "ActionType": "share-phone",
                "ActionBody": "Поділитись номером",
                "Text": "📱 Поділитись номером",
                "TextSize": "regular",
                "Rows": 1,
                "Columns": 6,
                "BgColor": "#2db9d1",
                "TextColor": "#ffffff",
            },
            {
                "ActionType": "reply",
                "ActionBody": "cancel",
                "Text": "❌ Скасувати",
                "TextSize": "regular",
                "Rows": 1,
                "Columns": 6,
            },
        ],
    }


def main_menu_kb():
    return {
        "Type": "keyboard",
        "DefaultHeight": False,
        "Buttons": [
            {
                "ActionType": "reply",
                "ActionBody": "start_appointment",
                "Text": "📝 Записатись в чергу",
                "TextSize": "regular",
                "Rows": 1,
                "Columns": 6,
            },
            {
                "ActionType": "reply",
                "ActionBody": "my_appointment",
                "Text": "📋 Мій запис",
                "TextSize": "regular",
                "Rows": 1,
                "Columns": 6,
            },
        ],
    }


def confirm_phone_kb():
    return {
        "Type": "keyboard",
        "DefaultHeight": False,
        "Buttons": [
            {
                "ActionType": "reply",
                "ActionBody": "phone_confirm",
                "Text": "✅ Так, вірно",
                "Rows": 1,
                "Columns": 3,
            },
            {
                "ActionType": "reply",
                "ActionBody": "phone_change",
                "Text": "✏️ Змінити",
                "Rows": 1,
                "Columns": 3,
            },
        ],
    }


def services_kb(services: list) -> dict:
    buttons = []
    for service in services:
        buttons.append({
            "ActionType": "reply",
            "ActionBody": f"service:{service.id}:{service.name}",
            "Text": service.name,
            "Rows": 1,
            "Columns": 6,
        })
    buttons.append({
        "ActionType": "reply",
        "ActionBody": "cancel",
        "Text": "❌ Скасувати",
        "Rows": 1,
        "Columns": 6,
    })
    return {"Type": "keyboard", "DefaultHeight": False, "Buttons": buttons}


def dates_kb(slots: list) -> dict:
    buttons = []
    for slot in slots:
        d = slot.date
        label = d.strftime("%d.%m.%Y")
        buttons.append({
            "ActionType": "reply",
            "ActionBody": f"date:{d.isoformat()}",
            "Text": label,
            "Rows": 1,
            "Columns": 6,
        })
    buttons.append({
        "ActionType": "reply",
        "ActionBody": "cancel",
        "Text": "❌ Скасувати",
        "Rows": 1,
        "Columns": 6,
    })
    return {"Type": "keyboard", "DefaultHeight": False, "Buttons": buttons}


def times_kb(times: list) -> dict:
    buttons = []
    for t in times:
        buttons.append({
            "ActionType": "reply",
            "ActionBody": f"time:{t}",
            "Text": t,
            "Rows": 1,
            "Columns": 2,
        })
    buttons.append({
        "ActionType": "reply",
        "ActionBody": "cancel",
        "Text": "❌ Скасувати",
        "Rows": 1,
        "Columns": 6,
    })
    return {"Type": "keyboard", "DefaultHeight": False, "Buttons": buttons}


def confirm_appointment_kb() -> dict:
    return {
        "Type": "keyboard",
        "DefaultHeight": False,
        "Buttons": [
            {
                "ActionType": "reply",
                "ActionBody": "appointment_confirm",
                "Text": "✅ Підтвердити",
                "Rows": 1,
                "Columns": 3,
            },
            {
                "ActionType": "reply",
                "ActionBody": "cancel",
                "Text": "❌ Скасувати",
                "Rows": 1,
                "Columns": 3,
            },
        ],
    }