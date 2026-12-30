from django import template
from django.templatetags.static import static
from django.urls import reverse
from django.utils.html import format_html

register = template.Library()

# Label, icon, URL name, and the path prefixes that belong to the item besides its own page.
NAV_ITEMS = [
    ("Today", "sun", "planning:today", ()),
    ("Calendar", "calendar", "planning:calendar", ("/calendar/",)),
    ("Plan", "layers", "planning:plan", ("/plan/", "/sessions/")),
    ("Progress", "chart-line", "progress:index", ("/progress/",)),
    ("More", "menu", "core:more", ("/exercises/", "/climbs/", "/tests/", "/settings/")),
]


@register.simple_tag
def icon(name):
    return format_html(
        '<svg class="icon" aria-hidden="true"><use href="{}#{}"></use></svg>',
        static("icons.svg"),
        name,
    )


OUTCOME_ICONS = {
    "great": "sparkles",
    "ok": "check",
    "bad": "trending-down",
    "injured": "bandage",
}


@register.simple_tag
def outcome_icon(outcome):
    return icon(OUTCOME_ICONS[outcome])


@register.inclusion_tag("components/nav.html", takes_context=True)
def nav(context):
    path = context["request"].path
    items = []
    for label, icon_name, url_name, prefixes in NAV_ITEMS:
        url = reverse(url_name)
        is_current = path == url or path.startswith(prefixes)
        if url_name == "planning:calendar":
            url += "#today"  # Phones stack the days, so open at today.
        items.append({"label": label, "icon": icon_name, "url": url, "is_current": is_current})
    return {"items": items}
