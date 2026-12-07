from datetime import date, datetime
from django import template
from catalog.models import SetariSecuritate

register = template.Library()

LUNI_SCURT = ['', 'ian.', 'feb.', 'mar.', 'apr.', 'mai', 'iun.', 'iul.', 'aug.', 'sep.', 'oct.', 'nov.', 'dec.']


def formateaza_data_ro(val, fmt=None):
    if not val:
        return ''
    if isinstance(val, datetime):
        val = val.date()
    if not isinstance(val, date):
        return str(val)

    if not fmt:
        try:
            fmt = SetariSecuritate.get_solo().format_data
        except Exception:
            fmt = 'd.m.Y'

    if fmt == 'd/m/Y':
        return val.strftime('%d/%m/%Y')
    elif fmt == 'Y-m-d':
        return val.strftime('%Y-%m-%d')
    elif fmt == 'd M Y':
        return f"{val.day:02d} {LUNI_SCURT[val.month]} {val.year}"
    return val.strftime('%d.%m.%Y')


@register.filter(name='fmt_data')
def fmt_data_filter(val, fmt=None):
    return formateaza_data_ro(val, fmt)
